from typing import Optional, Any, Union

from pydantic import PrivateAttr
from ksuid import KsuidMs
from psycopg.rows import dict_row

from app.utils import db
from . import base, address, contact


class BaseInsured(base.PavoBase):
    # if they have a UID, yay they use it
    # if not, they need name, addresses, and contact info
    uid: Optional[str]
    name: Optional[str]
    dba: Optional[str]  # never required
    # addresses and contact are added in subclasses


class InsuredRequestDTO(BaseInsured, base.DTO):
    # JONAH we do need to validate fields on incoming insureds
    # see below though, not hard
    addresses: Optional[address.InsuredAddressesRequestDTO]
    contact: Optional[contact.ReachableContactRequestDTO]

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if self.uid:
            for field in ["name", "addresses", "contact"]:
                if not getattr(self, field):
                    raise ValueError(
                        "insured name, addresses, and contact are required for new insureds, "
                        "or if not supplying a UID for a previous insured"
                    )


class InsuredPatchDTO(BaseInsured, base.DTO):
    """
    When patching addresses or contact information,
    please patch *all addresses* or the *entire contact* at once.
    We do not support partial updates to these,
    and you will erase the values in whatever fields you omit.
    """

    uid: Optional[str]
    addresses: Optional[address.InsuredAddressesRequestDTO]
    contact: Optional[contact.ReachableContactRequestDTO]

    def add_uid(self, uid: str):
        self.uid = uid


class InsuredResponseDTO(BaseInsured, base.DTO):
    uid: str
    addresses: Optional[address.InsuredAddressesResponseDTO]
    contact: Optional[contact.ReachableContactResponseDTO]


class Insured(BaseInsured):
    addresses: Optional[address.InsuredAddresses]
    contact: Optional[contact.ReachableContact]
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

    def to_dto(self) -> InsuredResponseDTO:
        """Create a response DTO from this object."""
        return InsuredResponseDTO(**self.dict())

    @classmethod
    async def from_dto(cls, obj: Union[InsuredRequestDTO, InsuredPatchDTO, None]):
        """
        Create an Insured object from a request DTO.
        Does not set `_parent`; you will have to do that.
        """
        if obj is None:
            return None

        # take advantage of the explicit from_dto() methods of these models
        # otherwise addresses, for example, will not populate its canonical form
        models = {}
        if obj.addresses:
            models["addresses"] = address.InsuredAddresses.from_dto(obj.addresses)
        if obj.contact:
            models["contact"] = contact.ReachableContact.from_dto(obj.contact)

        if isinstance(obj, InsuredRequestDTO) and not obj.uid:
            obj_dict = dict(obj)
            obj_dict.pop("uid", None)  # Remove 'uid' key if it's set to None
            d = {"uid": f"insd_{KsuidMs()}", **obj_dict}
            d.update(models)
            this = cls(**d)
            this._new = True
            this._synced_with_db = False
        else:
            assert obj.uid is not None, "must add uid before creating an Insured"
            d = dict(obj)
            d.update(models)
            this = cls(**d)
            this._new = False
            this._synced_with_db = False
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
        Generally for when this is a new insured.
        """
        record = self.to_record()
        dbUtils = await db.DatabaseUtil.create()
        query = dbUtils.insert(record.keys(), "reference", "insured")
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch insured.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "insured_uid", "reference", "insured")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Insured object.
        Does not set `_parent`, `_new`, or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        translations = {f"insured_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    def update_from_record(self, record: dict):
        """
        If you have an Insured object, and a dictionary shaped like a database record,
        use this to udpate your Insured object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {f"insured_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("addresses", None):
            d["addresses"] = address.InsuredAddresses(**d["addresses"])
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
        # JONAH I thought of also implementing a self.exists() after this but why
        # best pattern would be just record = await insured.get_record() and then if not record etc.
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                if self.new:
                    # is it really new? or have we seen this person before?
                    business = self.addresses.business
                    risk = (
                        business
                        if self.addresses.risk_matches_business_address
                        else self.addresses.risk
                    )
                    await cursor.execute(
                        """
                        select * from reference.insured
                        where insured_name = %(name)s
                            and dba = %(dba)s
                            and left(addresses #>> '{business, zip}', 5) = left(%(business_zip)s, 5)
                            and addresses #>> '{business, canonical}' = %(business_canonical)s
                            and left(addresses #>> '{risk, zip}', 5) = left(%(risk_zip)s, 5)
                            and addresses #>> '{risk, canonical}' = %(risk_canonical)s;
                        """,
                        {
                            "name": self.name,
                            "dba": self.dba,
                            "business_zip": business.zip,
                            "business_canonical": business.canonical,
                            "risk_zip": risk.zip,
                            "risk_canonical": risk.canonical,
                        },
                    )
                    return await cursor.fetchone()

                await cursor.execute(
                    "select * from reference.insured where insured_uid = %(uid)s;",
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = super().to_record()
        for k in ["uid", "name"]:
            record[f"insured_{k}"] = record.pop(k)
        return record

    @property
    def parent(self):
        if not hasattr(self, "_parent"):
            return None
        return self._parent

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


async def get_insured_email_for_insured_uid(insured_uid: str) -> Optional[str]:
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(
                "select contact from reference.insured where insured_uid = %(insured_uid)s;",
                {"insured_uid": insured_uid},
            )
            result = await cursor.fetchone()
            return result[0].get("email", None) if result else None


async def get_insured_email_for_insured_uid(insured_uid: str) -> Optional[str]:
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(
                "select contact from reference.insured where insured_uid = %(insured_uid)s;",
                {"insured_uid": insured_uid},
            )
            result = await cursor.fetchone()
            return result[0].get("email", None) if result else None
