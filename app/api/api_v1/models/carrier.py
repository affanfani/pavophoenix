from typing import Optional, Any, Union
from pydantic import validator, PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, address


class BaseCarrier(base.PavoBase):
    name: Optional[str]
    naic_code: Optional[str] = Field(alias="naicCode")
    # uid and addresses are added in subclasses


class NewCarrierDTO(base.PavoBase):
    name: str
    naic_code: str = Field(alias="naicCode")
    addresses: address.AddressesDTO


class CarrierRequestDTO(BaseCarrier):
    # if they have a UID, yay they use it
    # if not, they need name and either NAIC code or address(es)
    uid: Optional[str]
    addresses: Optional[address.AddressDTO]

    @validator("name")
    def has_name(cls, v, values):
        if not values.get("uid", None):
            enough = False
            for field in ["name", "naic_code"]:
                if values.get(field, None):
                    enough = True
            if not v:
                enough = False
            if not enough:
                raise ValueError(
                    "if not supplying a UID for a carrier, "
                    "you must include a name and either its NAIC code "
                    "or its business address."
                )
            return v


class CarrierResponseDTO(BaseCarrier):
    uid: str
    name: str
    naic_code: str = Field(alias="naicCode")
    addresses: address.AddressesDTO


class Carrier(BaseCarrier):
    uid: Optional[str]
    addresses: Optional[address.Addresses]
    _has_new_uid: bool = PrivateAttr()

    @classmethod
    def from_dto(cls, obj: Union[NewCarrierDTO, CarrierRequestDTO]):
        """Create an Carrier object out of an incoming DTO."""
        if isinstance(obj, NewCarrierDTO):
            result = cls(uid=f"carr_{KsuidMs()}", **obj.dict())
            result._has_new_uid = True
        else:
            result = cls(**obj.dict())
            result._has_new_uid = False
        return result

    def to_dto(self) -> CarrierResponseDTO:
        """Create a response DTO out of this object."""
        # if there was ever some conversion to think about with contacts, we'd do it here
        # otherwise it's very very simple
        return CarrierResponseDTO(**self.dict())

    @classmethod
    async def from_uid(cls, uid: str):
        carrier = cls(uid=uid)
        carrier_record = await carrier.get_record()
        carrier.update_from_record(carrier_record)
        return carrier

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Carrier object.
        """
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        return cls(**d)

    def update_from_record(self, record: dict):
        """
        If you have an Carrier object, and a dictionary shaped like a database record,
        use this to udpate your Carrier object with the values in the dictionary.
        """
        # TODO consider: this is modify-in-place. do we want that?
        # used above in Carrier.from_uid(uid)
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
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
                    ).fetchone()
                    return record
                else:
                    record = cursor.execute(
                        "select * from reference.carrier where carrier_uid = %(uid)s;",
                        {"uid": self.uid},
                    ).fetchone()
                    return record

    def to_record(self) -> Any:
        """Create a dictionary shaped like a database record out of this object."""
        d = super().to_record()
        for k in ["uid", "name"]:
            d[f"carrier_{k}"] = d.pop(k)
        return d

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new carrier.
        """
        record = self.to_record()
        query = db.insert(record.keys(), "reference", "carrier")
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
        Generally for when this is a patch carrier.
        """
        record = self.to_record()
        query = db.update(record.keys(), "carrier_uid", "reference", "carrier")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        return

    @property
    def has_new_uid(self):
        return self._has_new_uid
