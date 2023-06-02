from typing import Optional, Any, Union
from pydantic import validator, PrivateAttr, Field
from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, address


class BaseCarrier(base.PavoBase):
    name: Optional[str]
    naic_code: Optional[str]
    # uid and addresses are added in subclasses


class NewCarrierDTO(base.DTO):
    name: str
    naic_code: str
    addresses: address.AddressesDTO


class CarrierRequestDTO(BaseCarrier, base.DTO):
    # if they have a UID, yay they use it
    # if not, they need name and either NAIC code or address(es)
    uid: Optional[str]
    addresses: Optional[address.AddressesDTO]

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if self.uid:
            enough = False
            for field in ["name", "naic_code"]:
                if getattr(self, field):
                    enough = True
            if not getattr(self, "name"):
                enough = False
            if not enough:
                raise ValueError(
                    "if not supplying a UID for a carrier, "
                    "you must include a name and either its NAIC code "
                    "or its business address."
                )


class CarrierResponseDTO(BaseCarrier, base.DTO):
    uid: str
    name: str
    naic_code: str
    addresses: address.AddressesDTO


class Carrier(BaseCarrier):
    uid: Optional[str]
    addresses: Optional[address.Addresses]
    _parent: Optional[Any] = PrivateAttr()
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def __init__(self, **data):
        """
        This class is internal-only.
        So there is no harm in allowing its constructor to set private attributes.
        """
        super().__init__(**data)
        for private_attribute in ["parent", "new", "synced_with_db"]:
            if private_attribute in data:
                setattr(self, f"_{private_attribute}", data[private_attribute])
        return

    def to_dto(self) -> CarrierResponseDTO:
        """Create a response DTO out of this object."""
        return CarrierResponseDTO(**self.dict())

    @classmethod
    async def from_dto(cls, obj: Union[NewCarrierDTO, CarrierRequestDTO, None]):
        """
        Create a Carrier object from a request DTO.
        Does not set `_parent`.
        """
        if obj is None:
            return None

        if isinstance(obj, NewCarrierDTO):
            d = {"uid": f"carr_{KsuidMs()}", **dict(obj)}
            if obj.addresses:
                d["addresses"] = address.Addresses.from_dto(obj.addresses)
            this = cls(**d)
            this._new = True
            this._synced_with_db = False
        else:
            # there is no patch request
            # so incoming carrier requests can just be read from the database
            d = dict(obj)
            if obj.addresses:
                d["addresses"] = address.Addresses.from_dto(obj.addresses)
            this = cls(**d)
            record = await this.get_record()
            if not record:
                raise HTTPException(
                    status_code=404,
                    detail=f"carrier not found: {this.json(indent=4)}",
                )
            this.update_from_record(record)
            this._new = False
            this._synced_with_db = True
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        assert uid is not None

        this = cls(uid=uid, new=False)
        this_record = await this.get_record()

        if not this_record:
            raise HTTPException(
                status_code=404,
                detail=f"carrier not found: {this.json(indent=4)}",
            )

        this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into a Carrier object.
        Does not set `_parent`, `_new`, or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    def update_from_record(self, record: dict):
        """
        If you have a Carrier object, and a dictionary shaped like a database record,
        use this to udpate your Carrier object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("addresses", None):
            d["addresses"] = address.Addresses(**d["addresses"])
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                if self.new:
                    # is it really new? or have we seen this person before?
                    await cursor.execute(
                        """
                        SELECT *
                        FROM reference.carrier
                        WHERE naic_code = %(naic_code)s
                            OR (
                                    carrier_name = %(carrier_name)s
                                AND left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
                                AND carrier_address ->> 'canonical' = %(canonical)s
                            );
                        """,
                        {
                            "naic_code": self.naic_code,
                            "name": self.name,
                            "business_zip": self.addresses.business.zip,
                            "business_canonical": self.addresses.business.canonical,
                        },
                    )
                    return await cursor.fetchone()

                await cursor.execute(
                    "select * from reference.carrier where carrier_uid = %(uid)s;",
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = super().to_record()
        for k in ["uid", "name"]:
            record[f"carrier_{k}"] = record.pop(k)
        return record

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new carrier.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "reference", "carrier")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch carrier.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "carrier_uid", "reference", "carrier")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @property
    def parent(self):
        if not hasattr(self, "_parent"):
            return None
        return self._parent

    @property
    def level(self):
        return type(self.parent).__name__

    @property
    def new(self):
        if not hasattr(self, "_new"):
            return None
        return self._new

    @property
    def synced_with_db(self):
        if not hasattr(self, "_synced_with_db"):
            return None
        return self._synced_with_db
