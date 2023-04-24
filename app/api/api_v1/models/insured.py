# from typing import Optional, Any, Union
# from pydantic import validator, PrivateAttr
# from ksuid import KsuidMs
# from psycopg.rows import dict_row
# from app.utils import db
# from . import base, address, contact


from typing import Optional
from app.utils import address
from app.utils.io import PavoBase
from app.utils.models import Contact


class InsuredRequestDTO(PavoBase):
    uid: Optional[str]
    name: str
    dba: Optional[str]
    addresses: address.InsuredAddresses
    contact: Contact


# class BaseInsured(base.PavoBase):
#     # if they have a UID, yay they use it
#     # if not, they need name, addresses, and contact info
#     uid: Optional[str]
#     name: Optional[str]
#     dba: Optional[str]  # never required
#     # addresses and contact are added in subclasses


# class InsuredRequestDTO(BaseInsured):
#     # JONAH we do need to validate fields on incoming insureds
#     # see below though, not hard
#     addresses: Optional[address.InsuredAddressesRequestDTO]
#     contact: Optional[contact.ReachableContactRequestDTO]

#     @validator("name", "addresses", "contact")
#     def has_values(cls, v, values):
#         if not values.get("uid", None):
#             if not v:
#                 raise ValueError(
#                     "insured name, addresses, and contact are required for new insureds, "
#                     "or if not supplying a UID for a previous insured"
#                 )
#         return v


# class InsuredPatchDTO(BaseInsured):
#     uid: str
#     # JONAH here's a fiddly thing.
#     # if they patch, and they just want to change the contact phone, or line 2 of the address
#     # here maybe we just say dude change the whole thing or none of it
#     # no deep patches
#     # do you think we can ask people to do that? do you think we can pull it off without it being ugly?
#     # Benjamin I think that the general practice is to patch the entire entry
#     # because if we can pull it off, I think I really like this formulation
#     addresses: Optional[address.InsuredAddressesRequestDTO]
#     contact: Optional[contact.ReachableContactRequestDTO]


# class InsuredResponseDTO(BaseInsured):
#     uid: str
#     addresses: Optional[address.InsuredAddressesResponseDTO]
#     contact: Optional[contact.ReachableContactResponseDTO]


# class Insured(BaseInsured):
#     # JONAH I'd love your thoughts on a thing
#     # I'm thinking that sometimes a patch comes in, rather than a new record altogether
#     # so we keep the rules about what is and is not required at the DTO level!
#     # and here things are *not* required
#     # that way they can also accomodate patches
#     addresses: Optional[address.InsuredAddresses]
#     contact: Optional[contact.ReachableContact]
#     # by _new I really mean "it didn't come in with a UID; we had to assign one. it's likely new."
#     _new: bool = PrivateAttr()

#     @classmethod
#     def from_dto(cls, obj: Union[InsuredRequestDTO, InsuredPatchDTO]):
#         """Create an Insured object out of an incoming DTO."""
#         if isinstance(obj, InsuredRequestDTO) and not obj.uid:
#             result = cls(uid=f"insd_{KsuidMs()}", **obj.dict())
#             result._new = True
#         else:
#             result = cls(**obj.dict())
#             result._new = False
#         return result

#     def to_dto(self) -> InsuredResponseDTO:
#         """Create a response DTO out of this object."""
#         # if there was ever some conversion to think about with contacts, we'd do it here
#         # otherwise it's very very simple
#         return InsuredResponseDTO(**self.dict())

#     @classmethod
#     def from_record(cls, record: dict):
#         """
#         If you have a dictionary shaped like a database record,
#         use this to turn it into an Insured object.
#         """
#         translations = {"insured_uid": "uid", "insured_name": "name"}
#         d = {translations.get(k, k): v for k, v in record.items()}
#         return cls(**d)

#     def get_record(self) -> Optional[dict]:
#         """
#         Get any existing database record for this object (as a dictionary).
#         If there is none returns None.
#         """
#         # JONAH I thought of also implementing a self.exists() after this but why
#         # best pattern would be just record = insured.get_record() and then if not record etc.
#         with db.pool.connection() as connection:
#             with connection.cursor(row_factory=dict_row) as cursor:
#                 if self._new:
#                     # is it really new? or have we seen this person before?
#                     business = self.addresses.business
#                     risk = (
#                         business
#                         if self.addresses.risk_matches_business_address
#                         else self.addresses.risk
#                     )
#                     record = cursor.execute(
#                         """
#                         select * from reference.insured
#                         where insured_name = %(name)s
#                             and dba = %(dba)s
#                             and left(addresses #>> '{business, zip}', 5) = left(%(business_zip)s, 5)
#                             and addresses #>> '{business, canonical}' = %(business_canonical)s
#                             and left(addresses #>> '{risk, zip}', 5) = left(%(risk_zip)s, 5)
#                             and addresses #>> '{risk, canonical}' = %(risk_canonical)s;
#                         """,
#                         {
#                             "name": self.name,
#                             "dba": self.dba,
#                             "business_zip": business.zip,
#                             "business_canonical": business.canonical,
#                             "risk_zip": risk.zip,
#                             "risk_canonical": risk.canonical,
#                         },
#                     ).fetchone()
#                     return record
#                 else:
#                     record = cursor.execute(
#                         "select * from reference.insured where insured_uid = %(uid)s;",
#                         {"uid": self.uid},
#                     ).fetchone()
#                     return record

#     def to_record(self) -> Any:
#         """Create a dictionary shaped like a database record out of this object."""
#         d = super().to_record()
#         for k in ["uid", "name"]:
#             # JONAH I pretty consistently in the DB called things "insured_uid" and "insured_name", etc.
#             d[f"insured_{k}"] = d.pop(k)
#         return d

#     def save_to_db(self):
#         """
#         Save a new record to the database from this object.
#         First calls self.to_record(); you don't need to call that separately.
#         Generally for when this is a new insured.
#         """
#         record = self.to_record()
#         query = db.insert(record.keys(), "reference", "insured")
#         with db.pool.connection() as connection:
#             with connection.cursor(row_factory=dict_row) as cursor:
#                 # view the query: print(query.as_string(cursor))
#                 cursor.execute(query, record)
#         return

#     def update_db(self):
#         """
#         Update the database, based on this object and its UID.
#         First calls self.to_record(); you don't need to call that separately.
#         Generally for when this is a patch insured.
#         """
#         record = self.to_record()
#         query = db.update(record.keys(), "insured_uid", "reference", "insured")
#         with db.pool.connection() as connection:
#             with connection.cursor(row_factory=dict_row) as cursor:
#                 # view the query: print(query.as_string(cursor))
#                 cursor.execute(query, record)
#         return
