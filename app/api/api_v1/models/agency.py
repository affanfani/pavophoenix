from typing import Optional, Any
from pydantic import PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row

from . import base, address, contact
from app.utils import db


# NOTE reminder: DTOs inherit from `base.DTO` instead of just `base.PavoBase`.
#      `base.DTO` is the same except that it aliases fields as camelCase! 🐫


class BaseAgency(base.PavoBase):
    name: Optional[str]
    ga_uid: Optional[str]
    # UID, addresses, and contact, and field aliases are added in subclasses


class NewAgencyDTO(BaseAgency, base.DTO):
    # name, addresses, contact required; UID is irrelevant
    name: str
    addresses: address.AddressesDTO
    contact: contact.ReachableContactRequestDTO
    referral: Optional[str] = None
    ga_uid: Optional[str] = Field(alias="generalAgencyUID")


class AgencyResponseDTO(NewAgencyDTO):
    # same as NewAgencyDTO but will always have a UID
    uid: str


class Agency(BaseAgency, base.PavoBase):
    # add UID, addresses, and contact, all optional
    """
    A note on how the `ga_uid` and `ga_intermediary_uid` fields work:
    All general agencies (GAs) are also intermediaries.
    That's how they're stored in the database primarily, with intermediary UIDs.
    Then there are GA records that link to those.
    This way we don't inadvertently expose GA UIDs to other clients,
    and allow them to create agencies on that GA's behalf.
    `ga_intermediary_uid` is the UID of the agency's GA, *as an intermediary*.
    """

    uid: Optional[str]
    addresses: Optional[address.Addresses]
    contact: Optional[contact.ReachableContact]
    referral: Optional[str] = None
    ga_intermediary_uid: Optional[str]
    ga_short_name: Optional[str]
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

    def to_dto(self) -> AgencyResponseDTO:
        """Create a response DTO out of this object."""
        return AgencyResponseDTO(**self.dict())

    @classmethod
    async def does_exist(cls, obj: Optional[NewAgencyDTO]):
        """
        Check if Agency already exists.
        """


        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    SELECT COUNT(*) as match_count
                    FROM reference.agency
                    WHERE (
                    agency_name = %(name)s
                    AND addresses->'business'->>'state' = %(state)s
                    AND addresses->'business'->>'zip' = %(zip)s
                    )
                    OR (
                    addresses->'business'->>'state' = %(state)s
                    AND addresses->'business'->>'zip' = %(zip)s
                    AND addresses->'business'->>'address1' = %(address1)s
                    );
                    """,
                    {
                    "name": obj.name,
                    "state": obj.addresses.business.state,
                    "zip": obj.addresses.business.zip,
                    "address1": obj.addresses.business.address1
                    }
                )

                record = await cursor.fetchone()
                if record and record["match_count"] > 0:
                    return True
            
            return False

    
    @classmethod
    def from_dto(cls, obj: Optional[NewAgencyDTO]):
        """
        Create an Agency object from a request DTO.
        Does not set `_parent` or `_ga_intermediary_uid`.
        """
        # take advantage of the explicit from_dto() methods of these models
        # this was especially important when we had special handlers for address formats
        models = {}
        if obj.addresses:
            models["addresses"] = address.Addresses.from_dto(obj.addresses)
        if obj.contact:
            models["contact"] = contact.ReachableContact.from_dto(obj.contact)

        d = {"uid": f"agcy_{KsuidMs()}", **dict(obj)}
        d.update(models)
        this = cls(**d)
        this._new = True
        this._synced_with_db = False
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        this = cls(uid=uid, new=False)
        this_record = await this.get_record()
        this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Agency object.
        Does not set `_parent`, `_new`, or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        `self.get_record()` -- for comparison -- will also include `intermediary_uid`;
        if your dictionary includes that, `Agency.from_record()` will add it to the object.
        """
        translations = {
            "agency_uid": "uid",
            "agency_name": "name",
            "intermediary_uid": "ga_intermediary_uid",
            "short_name": "ga_short_name",
        }
        d = {translations.get(k, k): v for k, v in record.items()}
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    def update_from_record(self, record: dict):
        """
        If you have an Agency object, and a dictionary shaped like a database record,
        use this to udpate your Agency object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        `self.get_record()` -- for comparison -- will also include `intermediary_uid`;
        if your dictionary includes that, `self.update_from_record()` will add it to the object.
        """
        translations = {
            "agency_uid": "uid",
            "agency_name": "name",
            "intermediary_uid": "ga_intermediary_uid",
            "short_name": "ga_short_name",
        }
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("addresses", None):
            d["addresses"] = address.Addresses(**d["addresses"])
        if d.get("contact", None):
            d["contact"] = contact.Contact(**d["contact"])
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)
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
                    # TODO consider any checks whether the agent already exists
                    # skipping for now
                    # but Todd at Capital Finance really cares about this actually
                    # for now, if it's new, there's no record to get
                    pass
                else:
                    await cursor.execute(
                        """
                        select a.*, ga.intermediary_uid, ga.short_name
                        from reference.agency a
                            left join reference.general_agency ga
                                on a.ga_uid = ga.ga_uid
                        where a.agency_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    )
                    record = await cursor.fetchone()
        return record

    def to_record(self) -> dict[str, Any]:
        """
        Create a dictionary shaped like a database record out of this object.
        Does not include the intermediary_uid of the GA.
        """
        record = super().to_record()
        translations = {
            "agency_uid": "uid",
            "agency_name": "name",
            "intermediary_uid": "ga_intermediary_uid",
            "short_name": "ga_short_name",
        }
        for k, v in translations.items():
            record[k] = record.pop(v)
        return record

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new agency.
        """
        record = self.to_record()
        for skip in ["intermediary_uid", "short_name"]:
            record.pop(skip, None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "reference", "agency")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return
    
    async def add_to_blacklist(self):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor() as cursor:
                await cursor.execute(
                    """
                    insert into mapping.provider_blacklist
                    (agency_uid, provider_uid)
                    values (%(agency_uid)s, 'prov_2NhNBJHqi9JVYBQirwpTFc0iTNw');
                    """,
                    {"agency_uid": self.uid},
                )
                await connection.commit()
        return

    async def update_db(self):
        # TODO much later, add code to patch agencies
        raise NotImplementedError(f"patches to agencies have not yet been implemented")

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


# How the contact field is stored as JSONB
# '{"name": "Katie Wexler", "email": "hello@pavoinsure.com", "phone": "(949) 683-7050"}'


async def get_broker_email_for_agency_uid(agency_uid: str) -> str:
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(
                """
                select contact
                from reference.agency
                where agency_uid = %(agency_uid)s;
                """,
                {"agency_uid": agency_uid},
            )
            record = await cursor.fetchone()
    if record:
        return record[0].get("email", "")
    return None
