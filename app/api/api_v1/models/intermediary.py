from typing import Optional, Any, Union, Literal
from pydantic import validator, PrivateAttr
from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg import sql
from psycopg.rows import dict_row
from app.utils import db
from . import base, address, contact


class BaseIntermediary(base.PavoBase):
    name: Optional[str]
    # uid, addresses, contact, and placement are added in subclasses


class NewIntermediaryDTO(base.DTO):
    # only requiring the contact to be reachable here, on initial intake
    name: str
    addresses: address.AddressesDTO
    contact: contact.ReachableContactRequestDTO


class IntermediaryRequestDTO(BaseIntermediary, base.DTO):
    # if they have a UID, yay they use it
    # if not, they need name and address(es)
    # NOTE we do not check or require contact info for such cases
    # *placement* only comes into play within policies and applications
    uid: Optional[str]
    addresses: Optional[address.AddressesDTO]
    contact: Optional[contact.ContactRequestDTO]

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if self.uid:
            for field in ["name", "addresses"]:
                if not getattr(self, field):
                    raise ValueError(
                        "intermediary name and address(es) are required unless you have a UID"
                    )


class NumberedIntermediaryRequestDTO(IntermediaryRequestDTO):
    placement: Optional[int] = 1  # numbering starts from the agent


class IntermediaryResponseDTO(BaseIntermediary, base.DTO):
    uid: str
    name: str
    addresses: address.AddressesDTO
    contact: Optional[contact.ContactResponseDTO]


class NumberedIntermediaryResponseDTO(IntermediaryResponseDTO):
    placement: Optional[int]


class Intermediary(BaseIntermediary):
    # NOTE no _parent field; only numbered intermediaries have parents
    uid: Optional[str]
    addresses: Optional[address.Addresses]
    contact: Optional[contact.Contact]
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def __init__(self, **data):
        """
        This class is internal-only.
        So there is no harm in allowing its constructor to set private attributes.
        """
        super().__init__(**data)
        for private_attribute in ["new", "synced_with_db"]:
            if private_attribute in data:
                setattr(self, f"_{private_attribute}", data[private_attribute])
        return

    def to_dto(self) -> IntermediaryResponseDTO:
        """Create a response DTO out of this object."""
        return IntermediaryResponseDTO(**self.dict())

    @classmethod
    async def from_dto(
        cls,
        obj: Union[
            NewIntermediaryDTO,
            IntermediaryRequestDTO,
            NumberedIntermediaryRequestDTO,  # for NumberedIntermediaryRequest.from_dto()
            None,
        ],
    ):
        """Create an Carrier object from a request DTO."""
        if not obj:
            return None

        # take advantage of the explicit from_dto() methods of these models
        # otherwise addresses, for example, will not populate its canonical form
        models = {}
        if obj.addresses:
            models["addresses"] = address.Addresses.from_dto(obj.addresses)
        if obj.contact:
            models["contact"] = contact.ReachableContact.from_dto(obj.contact)

        if isinstance(obj, NewIntermediaryDTO):
            d = {"uid": f"int_{KsuidMs()}", **dict(obj)}
            d.update(models)
            this = cls(**d)
            this._new = True
            this._synced_with_db = False
        else:
            # there is no patch request
            # so incoming intermediary requests can just be read from the database
            d = dict(obj)
            d.update(models)
            this = cls(**d)
            record = await this.get_record()
            if not record:
                raise HTTPException(
                    status_code=404,
                    detail=f"intermediary not found: {this.json(indent=4)}",
                )
            this.update_from_record(record)
            this._new = False
            this._synced_with_db = True
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        this = cls(uid=uid, new=False)
        this_record = await this.get_record()
        this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new intermediary.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "reference", "intermediary")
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
        Generally for when this is a patch intermediary.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "intermediary_uid", "reference", "intermediary")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Intermediary object.
        Does not set `_parent`, `_new` or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        translations = {f"intermediary_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    def update_from_record(self, record: dict):
        """
        If you have an Intermediary object, and a dictionary shaped like a database record,
        use this to udpate your Intermediary object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {f"intermediary_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("addresses", None):
            d["addresses"] = address.Addresses(**d["addresses"])
        if d.get("contact", None):
            d["contact"] = contact.Contact(**d["contact"])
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
                        FROM reference.intermediary
                        WHERE intermediary_name = %(name)s
                            AND left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                            AND intermediary_address ->> 'canonical' = %(canonical)s;
                        """,
                        {
                            "name": self.name,
                            "zip": self.addresses.business.zip,
                            "canonical": self.addresses.business.canonical,
                        },
                    )
                    return await cursor.fetchone()

                await cursor.execute(
                    "select * from reference.intermediary where intermediary_uid = %(uid)s;",
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = super().to_record()
        for k in ["uid", "name"]:
            record[f"intermediary_{k}"] = record.pop(k)
        return record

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


class NumberedIntermediary(base.PavoBase):
    id: Optional[int]
    intermediary: Optional[Intermediary]
    placement: Optional[int]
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

    def to_dto(self) -> NumberedIntermediaryResponseDTO:
        """Create a response DTO out of this object."""
        d = {**self.intermediary.dict(), "placement": self.placement}
        return NumberedIntermediaryResponseDTO(**d)

    @classmethod
    async def from_dto(cls, obj: Optional[NumberedIntermediaryRequestDTO]):
        """
        Create a NumberedIntermediary object from a request DTO.
        Does not set `_parent`.
        """
        if not obj:
            return None

        d = {
            "intermediary": await Intermediary.from_dto(obj),
            "placement": obj.placement,
        }
        this = cls(**d)
        this._new = True
        this._synced_with_db = False
        return this

    @classmethod
    async def from_uid(
        cls, parent_uid: str, level: Literal["Application", "Policy"], placement: int
    ):
        record = await cls.get_record(
            parent_uid=parent_uid, level=level, placement=placement
        )
        this = cls.from_record(record, level=level)
        this._new = False
        this._synced_with_db = True
        return this

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(
            record.keys(), "funnel", f"{self.level.lower()}_intermediary"
        )
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    async def from_record(cls, record: dict, level: Literal["Application", "Policy"]):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into a NumberedIntermediary object.
        Does not set `_parent`, `_new`, or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        d = {
            "id": record[f"{level.lower()}_intermediary_uid"],
            "intermediary": Intermediary.from_uid(record["intermediary_uid"]),
            "placement": record["placement"],
        }
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    @classmethod
    async def get_record(
        cls, parent_uid: str, level: Literal["Application", "Policy"], placement: int
    ):
        query = sql.SQL(
            """
            select *
            from funnel.{}
            where {} = {}
                and {} = {};
            """
        ).format(
            sql.Identifier(f"{level.lower()}_intermediary"),
            sql.Identifier(f"{level.lower()}_uid"),
            sql.Placeholder(name="parent_uid"),
            sql.Identifier("placement"),
            sql.Placeholder(name="placement"),
        )
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(
                    query, {"parent_uid": parent_uid, "placement": placement}
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        field = f"{self.level.lower()}_uid"
        record = {
            field: self.parent.uid,
            "intermediary_uid": self.intermediary.uid,
            "placement": self.placement,
        }
        return record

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


async def get_numbered_records(
    parent_uid: str, level: Literal["Application", "Policy"]
) -> list[dict[str, Any]]:
    """
    Get all the intermediary records in the database associated with this object.
    If none exist, returns an empty list.
    """
    query = sql.SQL("select * from funnel.{} where {} = {};").format(
        sql.Identifier(f"{level.lower()}_intermediary"),
        sql.Identifier(f"{level.lower()}_uid"),
        sql.Placeholder(name="parent_uid"),
    )
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            # view the query: logger.info(query.as_string(cursor))
            await cursor.execute(query, {"parent_uid": parent_uid})
            return await cursor.fetchall()


async def delete_numbered_intermediaries(
    parent_uid: str, level: Literal["Application", "Policy"]
):
    """
    Delete all the intermediary records in the database associated with this object.
    """
    query = sql.SQL("delete from funnel.{} where {} = {};").format(
        sql.Identifier(f"{level.lower()}_intermediary"),
        sql.Identifier(f"{level.lower()}_uid"),
        sql.Placeholder(name="parent_uid"),
    )
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            # view the query: logger.info(query.as_string(cursor))
            await cursor.execute(query, {"parent_uid": parent_uid})
            await connection.commit()
