class IntermediaryRequestDTO(base.PavoBase):
    uid: Optional[str]
    name: Optional[str]
    addresses: Optional[address.EntityAddresses]
    contact: Optional[contact.Contact]
    placement: Optional[int] = 1  # numbering starts from the agent


from typing import Optional, Any, Union
from pydantic import validator, PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, address, contact


class BaseIntermediary(base.PavoBase):
    name: Optional[str]
    # uid, addresses, contact, and placement are added in subclasses


class NewIntermediaryDTO(base.PavoBase):
    # only requiring the contact to be reachable here, on initial intake
    name: str
    addresses: address.AddressesDTO
    contact: contact.ReachableContactRequestDTO


class IntermediaryRequestDTO(BaseIntermediary):
    # if they have a UID, yay they use it
    # if not, they need name and address(es)
    # NOTE we do not check or require contact info for such cases
    # *placement* only comes into play within policies and applications
    uid: Optional[str]
    addresses: Optional[address.AddressDTO]
    placement: Optional[int] = 1  # numbering starts from the agent

    @validator("name", "addresses")
    def has_values(cls, v, values):
        if not values.get("uid", None):
            if not v:
                raise ValueError(
                    "intermediary name and address(es) are required unless you have a UID"
                )
        return v


class IntermediaryResponseDTO(BaseIntermediary):
    uid: str
    name: str
    addresses: address.AddressesDTO
    contact: contact.ContactResponseDTO
    placement: Optional[int]


class Intermediary(BaseIntermediary):
    uid: Optional[str]
    addresses: Optional[address.Addresses]
    contact: Optional[contact.Contact]
    _has_new_uid: bool = PrivateAttr()

    @classmethod
    def from_dto(cls, obj: Union[NewIntermediaryDTO, IntermediaryRequestDTO]):
        """Create an Intermediary object out of an incoming DTO."""
        if isinstance(obj, NewIntermediaryDTO):
            result = cls(uid=f"int_{KsuidMs()}", **obj.dict())
            result._has_new_uid = True
        else:
            result = cls(**obj.dict())
            result._has_new_uid = False
        return result

    def to_dto(self) -> IntermediaryResponseDTO:
        """Create a response DTO out of this object."""
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return IntermediaryResponseDTO(**self.dict())

    @classmethod
    async def from_uid(cls, uid: str):
        intermediary = cls(uid=uid)
        intermediary_record = await intermediary.get_record()
        intermediary.update_from_record(intermediary_record)
        return intermediary

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Intermediary object.
        """
        translations = {f"intermediary_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        return cls(**d)

    def update_from_record(self, record: dict):
        """
        If you have an Intermediary object, and a dictionary shaped like a database record,
        use this to udpate your Intermediary object with the values in the dictionary.
        """
        # TODO consider: this is modify-in-place. do we want that?
        # used above in Intermediary.from_uid(uid)
        translations = {f"intermediary_{field}": field for field in ["uid", "name"]}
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
                    # is it really new? or have we seen this person before?
                    record = cursor.execute(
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
                    ).fetchone()
                    return record
                else:
                    record = cursor.execute(
                        "select * from reference.intermediary where intermediary_uid = %(uid)s;",
                        {"uid": self.uid},
                    ).fetchone()
                    return record

    def to_record(self) -> Any:
        """Create a dictionary shaped like a database record out of this object."""
        d = super().to_record()
        for k in ["uid", "name"]:
            d[f"intermediary_{k}"] = d.pop(k)
        return d

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new intermediary.
        """
        record = self.to_record()
        query = db.insert(record.keys(), "reference", "intermediary")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        self._has_new_uid = False
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch intermediary.
        """
        record = self.to_record()
        query = db.update(
            record.keys(), "intermediary_uid", "reference", "intermediary"
        )
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        return

    @property
    def has_new_uid(self):
        return self._has_new_uid


class IntermediariesRequestDTO(base.PavoBase):
    uid: Optional[str]
    addresses: Optional[address.AddressDTO]
    placement: Optional[int] = 1  # numbering starts from the agent

    @validator("name", "addresses")
    def has_values(cls, v, values):
        if not values.get("uid", None):
            if not v:
                raise ValueError(
                    "intermediary name and address(es) are required unless you have a UID"
                )
        return v
