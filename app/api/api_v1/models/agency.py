from typing import Optional, Any
from pydantic import PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, address, contact


class BaseAgency:
    uid: Optional[str]
    name: Optional[str]
    ga_uid: Optional[str]
    # addresses and contact are added in subclasses


class NewAgencyDTO(base.PavoBase):
    name: str
    addresses: address.AddressesDTO
    contact: contact.ReachableContactRequestDTO
    ga_uid: Optional[str] = Field(alias="generalAgencyUID")


class AgencyResponseDTO(base.PavoBase):
    uid: str
    name: str
    addresses: address.AddressDTO
    contact: contact.ReachableContactResponseDTO
    ga_uid: Optional[str] = Field(alias="generalAgencyUID")


class Agency(base.PavoBase):
    uid: Optional[str]
    name: Optional[str]
    addresses: Optional[address.Addresses]
    contact: Optional[contact.ReachableContact]
    ga_uid: Optional[str]
    # all GAs are also intermediaries
    # they have UIDs as intermediaries as well
    # that way we don't inadvertently expose GA UIDs to other clients
    # and they can create agencies on that GA's behalf
    # _ga_intermediary_uid is the intermediary UID of the agency's GA
    _ga_intermediary_uid: Optional[str] = PrivateAttr()
    _has_new_uid: bool = PrivateAttr()

    @classmethod
    def from_dto(cls, obj: NewAgencyDTO):
        """Create an Agency object out of an incoming DTO."""
        result = cls(uid=f"agecy_{KsuidMs()}", **obj.dict())
        result._has_new_uid = True
        return result

    def to_dto(self) -> AgencyResponseDTO:
        """Create a response DTO out of this object."""
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return AgencyResponseDTO(**self.dict())

    @classmethod
    async def from_uid(cls, uid: str):
        agency = cls(uid=uid)
        agency_record = await agency.get_record()
        agency.update_from_record(agency_record)
        return agency

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Agency object.
        self.get_record() will also include intermediary_uid;
        if your dictionary includes that, Agency.from_record() will add it to the object.
        """
        translations = {f"agency_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        result = cls(**d)
        if "intermediary_uid" in d:
            result._ga_intermediary_uid = d["intermediary_uid"]
        return result

    def update_from_record(self, record: dict):
        """
        If you have an Agency object, and a dictionary shaped like a database record,
        use this to udpate your Agency object with the values in the dictionary.
        self.get_record() will also include intermediary_uid;
        if your dictionary includes that, self.update_from_record() will add it to the object.
        """
        # TODO consider: this is modify-in-place. do we want that?
        # used above in Agency.from_uid(uid)
        translations = {
            f"agency_uid": "uid",
            "agency_name": "name",
            "intermediary_uid": "_ga_intermediary_uid",
        }
        d = {translations.get(k, k): v for k, v in record.items()}
        for k, v in d.items():
            setattr(self, k, v)

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                if self._has_new_uid:
                    # TODO consider any checks whether the agent already exists
                    # skipping for now
                    # but Todd at Capital Finance really cares about this actually
                    # for now, if it's new, there's no record to get
                    pass
                else:
                    record = cursor.execute(
                        """
                        select a.*, ga.intermediary_uid
                        from reference.agency a
                            left join reference.general_agency ga
                                on a.ga_uid = ga.ga_uid
                        where a.agency_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    ).fetchone()
                    return record

    def to_record(self) -> Any:
        """
        Create a dictionary shaped like a database record out of this object.
        Does not include the intermediary_uid of the GA.
        """
        d = super().to_record()
        for k in ["uid", "name"]:
            d[f"agency_{k}"] = d.pop(k)
        return d

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new agency.
        """
        record = self.to_record()
        query = db.insert(record.keys(), "reference", "agency")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        self._has_new_uid = False
        return

    async def update_db(self):
        # TODO much later, add code to patch agencies
        raise NotImplementedError(f"patches to agencies have not yet been implemented")

    @property
    def ga_intermediary_uid(self):
        return self._ga_intermediary_uid

    @property
    def has_new_uid(self):
        return self._has_new_uid


class AgencyForXML(base.PavoBase):
    name: str
    addresses: address.EntityAddresses
    contact: contact.ReachableContact
    uid: str
