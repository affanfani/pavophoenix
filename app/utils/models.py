# # TODO Quote, QuoteTerms, PolicyQuote, PatchQuote, ResponseAgreement
# # NOTE we *could*, when working with policies and applications,
# # capture the intermediary_uid of any general agency on the app,
# # and then throw an informative error if they try to include the GA as an intermediary
# # but that's more work that might not even be useful, and I just want to get this done.

# import decimal, re, json, os
# from psycopg import sql
# from psycopg.rows import dict_row
# from pydantic import EmailStr, validator, PrivateAttr
# from typing import Optional, Literal
# from enum import Enum
# from datetime import date


# from . import address, db
# from ..api.api_v1.models import base
# from ksuid import KsuidMs

# # NOTE the code where I check the number of intermediaries... this may not be universal for all providers ever.
# # (some may allow more... if we even care lol.) we can revisit this later.
# # TODO consider FastAPI "response model": https://fastapi.tiangolo.com/tutorial/response-model/
# # see https://stackoverflow.com/a/65907609 for inspiration on subclass structure
# # request and response types are split out even if they could be collapsed as the same
# # this way we don't waste time with CRUD operations when we're simply marshaling return values

# context = decimal.getcontext()
# context.rounding = decimal.ROUND_HALF_UP


# # OK
# # TODO: consider removing any fee types that don't apply,
# # so they don't show up in the docs
# class PolicyLevelFeeType(str, Enum):
#     POLICY_FEE = "Policy Fee"
#     TAX_STAMP_FEE = "Tax or Stamp Fee"
#     BPOKER_FEE = "Broker Fee"
#     INSPECTION_FEE = "Inspection Fee"


# # OK
# class ApplicationLevelFeeType(str, Enum):
#     SETUP_FEE = "Setup Fee"
#     DOC_STAMP_FEE = "Doc or Stamp Fee"


# # OK
import re
from typing import Optional
from pydantic import EmailStr, validator
from ..api.api_v1.models import base


class Contact(base.PavoBase):
    # sometimes it's just for reference and maybe matching
    name: Optional[str]
    phone: Optional[str]
    fax: Optional[str]
    email: Optional[EmailStr]

    @validator("phone")
    def check_phone(cls, v):
        return validate_phone(v)

    @validator("fax")
    def check_fax(cls, v):
        return validate_phone(v, type="fax")

    @validator("email")
    def check_email(cls, v):
        return v.lower()


# # # OK
class ReachableContact(Contact):
    """Name, phone, and email are required for agencies and insureds.
    Contact info for other entities is sometimes spotty."""

    # this is for cases where you actually may have to contact them,
    # so we want to enforce that you'll have name, phone, and email
    name: str
    phone: str
    email: EmailStr


# class BaseInsured(base.PavoBase):
#     # if they have a UID, yay they use it
#     # if not, they need all the rest minus dba (optional)
#     uid: Optional[str]
#     name: Optional[str]
#     dba: Optional[str]  # never required
#     addresses: Optional[address.InsuredAddresses]
#     contact: Optional[ReachableContact]


# class RequestInsured(BaseInsured):
#     # name, addresses, and contact are all required if no UID,
#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # if UID, pull the record from the DB if it exists
#                 # and overrwrite any other values on the insured with what you find
#                 if self.uid:
#                     existing_record = cur.execute(
#                         """
#                         select * from reference.insured
#                         where insured_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     ).fetchone()
#                     if not existing_record:
#                         raise ValueError(f"insured '{self.uid}' does not exist")

#                     self.name = existing_record["insured_name"]
#                     self.dba = existing_record["dba"]
#                     self.addresses = address.InsuredAddresses(
#                         **existing_record["addresses"]
#                     )
#                     self.contact = ReachableContact(**existing_record["contact"])
#                     return

#                 # if no UID, require name, addresses, and contact
#                 if (not self.name) or (not self.addresses) or (not self.contact):
#                     raise ValueError(
#                         "name, addresses, and contact are required for new insureds. "
#                         "for existing insureds, supply the UID."
#                     )

#                 # if all 3, check for an exact match in the DB (name, DBA, business + risk addresses)
#                 # reasoning: I really don't want to keep proliferating insured IDs if they forget to include it,
#                 # and in my estimation so far there's no harm in returning a UID (as with carriers and intermediaries)
#                 # we add risk address because otherwise if multiple applications were submitted for different risk addresses,
#                 # all but the first risk address would be written over.
#                 # NOTE this also means that technically an insured UID and record refer to an insured/risk address combo.
#                 # TODO! there could be a lot of rethinking here. what if an insured wants to bundle multiple policies from different risk addresses?
#                 existing_record = cur.execute(
#                     """
#                     select * from reference.insured
#                     where insured_name = %(name)s
#                         and dba = %(dba)s
#                         and left(addresses #>> '{business, zip}', 5) = left(%(business_zip)s, 5)
#                         and addresses #>> '{business, canonical}' = %(business_canonical)s
#                         and left(addresses #>> '{risk, zip}', 5) = left(%(risk_zip)s, 5)
#                         and addresses #>> '{risk, canonical}' = %(risk_canonical)s;
#                     """,
#                     {
#                         "name": self.name,
#                         "dba": self.dba,
#                         "business_zip": self.addresses.business.zip,
#                         "business_canonical": self.addresses.business.canonical,
#                         "risk_zip": self.addresses.risk.zip,
#                         "risk_canonical": self.addresses.risk.canonical,
#                     },
#                 ).fetchone()
#                 if existing_record:
#                     self.uid = existing_record["insured_uid"]
#                     self.name = existing_record["insured_name"]
#                     self.dba = existing_record["dba"]
#                     self.addresses = address.InsuredAddresses(
#                         existing_record["addresses"]
#                     )
#                     self.contact = ReachableContact(**existing_record["contact"])
#                     return

#                 # if no match, generate a new UID and add a record to the DB
#                 self.uid = f"insd_{KsuidMs()}"
#                 cur.execute(
#                     """
#                     insert into reference.insured (
#                           insured_uid
#                         , insured_name
#                         , dba
#                         , addresses
#                         , contact
#                     )
#                     values (
#                           %(uid)s
#                         , %(name)s
#                         , %(dba)s
#                         , %(addresses)s
#                         , %(contact)s
#                     );
#                     """,
#                     dict(db.jsonize(self)),
#                 )
#         return


# class PatchInsured(BaseInsured):
#     uid: str

#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = cur.execute(
#                     """
#                     select insured_uid from reference.insured
#                     where insured_uid = %(uid)s;
#                     """,
#                     {"uid": self.uid},
#                 ).fetchone()
#                 if not existing_record:
#                     raise ValueError(f"insured '{self.uid}' does not exist")

#                 # update any fields included
#                 if self.name:
#                     cur.execute(
#                         """
#                         update reference.insured
#                         set insured_name = %(name)s
#                         where insured_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "name": self.name},
#                     )
#                 if self.dba:
#                     cur.execute(
#                         """
#                         update reference.insured
#                         set dba = %(dba)s
#                         where insured_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "dba": self.dba},
#                     )
#                 if self.addresses:
#                     cur.execute(
#                         """
#                         update reference.insured
#                         set addresses = %(addresses)s
#                         where insured_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "addresses": self.addresses.json()},
#                     )
#                 if self.contact:
#                     cur.execute(
#                         """
#                         update reference.insured
#                         set contact = %(contact)s
#                         where insured_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "contact": self.contact.json()},
#                     )
#                 # fill out remaining fields to return updated record
#                 updated_record = cur.execute(
#                     """
#                     select * from reference.insured
#                     where insured_uid = %(uid)s;
#                     """,
#                     {"uid": self.uid},
#                 ).fetchone()
#                 self.name = updated_record["insured_name"]
#                 self.dba = updated_record["dba"]
#                 self.addresses = address.InsuredAddresses(**updated_record["addresses"])
#                 self.contact = ReachableContact(**updated_record["contact"])
#         return


# class ResponseInsured(BaseInsured):
#     # ResponseInsured is not technically needed; UID is already present, and not as a PrivateAttr.
#     # (so we can just return a BaseInsured)
#     # I maintain the Request/Response structure for parallelism
#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         return cls(**d)


# class ResponseAgency(base.PavoBase):
#     uid: str
#     name: str
#     addresses: address.EntityAddresses
#     contact: ReachableContact
#     generalAgency: Optional[str]

#     @classmethod
#     def create_response(cls, obj):
#         print("try response")
#         print(obj.dict())
#         d = obj.dict()
#         d["uid"] = obj.uid
#         return cls(**d)


# class RequestCarrier(base.PavoBase):
#     """If UID is not supplied, name is required along with either NAIC code or address."""

#     uid: Optional[str]
#     name: Optional[str]
#     naicCode: Optional[str]
#     address: Optional[address.Address]

#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # if UID, populate remaining fields from DB
#                 if self.uid:
#                     properties = cur.execute(
#                         "select * from reference.carrier where carrier_uid = %(carrier_uid)s",
#                         {"carrier_uid": self.uid},
#                     ).fetchone()
#                     if properties is None:
#                         raise ValueError(f"carrier '{self.uid}' not found")
#                     self.name = properties["carrier_name"]
#                     self.naicCode = properties["naic_code"]
#                     self.address = address.Address(**properties["carrier_address"])
#                     return

#                 if (not self.name) or ((not self.naicCode) and (not self.address)):
#                     raise ValueError(
#                         "if not including a carrier UID, must include a name and either NAIC code or address."
#                     )

#                 # if NAIC code, populate remaining fields from first match
#                 if self.naicCode:
#                     properties = cur.execute(
#                         """
#                         select * from reference.carrier
#                         where carrier_name = %(name)s
#                             and naic_code = %(naicCode)s;
#                         """,
#                         {"name": self.name, "naicCode": self.naicCode},
#                     ).fetchone()
#                     if properties is None:
#                         raise ValueError(
#                             f"NAIC code '{self.naicCode}' not found for carrier '{self.name}'"
#                         )

#                     self.uid = properties["carrier_uid"]
#                     self.address = address.Address(**properties["carrier_address"])
#                     return

#                 # if address, populate remaining fields from database
#                 # currently must be an exact match on name and address (canonical form and first 5 of zip)
#                 # if multiple matches, uses first match returned
#                 # when a match is found, if any fields don't match what's in the DB they are overwritten
#                 # nothing new is written *to* the database
#                 # TODO LATER make this more forgiving, or just consider this flow
#                 properties = cur.execute(
#                     """
#                     select carrier_uid
#                         , carrier_name
#                         , naic_code
#                         , carrier_address
#                     from reference.carrier
#                     where carrier_name = %(carrier_name)s
#                         and left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
#                         and carrier_address ->> 'canonical' = %(canonical)s;
#                     """,
#                     {
#                         "carrier_name": self.name,
#                         "zip": self.address.zip,
#                         "canonical": self.address.canonical,
#                     },
#                 ).fetchone()
#                 if not properties:
#                     raise ValueError(
#                         "no carrier found"
#                         f" with name '{self.name}'"
#                         f" and address '{self.address.json(indent=4)}'"
#                     )

#                 self.uid = properties["carrier_uid"]
#                 self.name = properties["carrier_name"]
#                 self.naicCode = properties["naic_code"]
#                 self.address = address.Address(**properties["carrier_address"])
#         return


# class ResponseCarrier(base.PavoBase):
#     uid: str
#     name: str
#     naicCode: Optional[str]  # not making naicCode required for now
#     address: address.Address

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["uid"] = obj.uid
#         return cls(**d)


# class NewIntermediary(base.PavoBase):
#     """Intermediaries are any entities that stand between the carrier and the retail agent:
#     MGA, wholesaler, non-retail broker, etc."""

#     name: str
#     address: address.Address
#     contact: ReachableContact
#     _uid: str = PrivateAttr()

#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # check for pre-existing exact match before inserting a new record
#                 # NOTE we do *not* check the contact info
#                 # we also don't have a PATCH for that; they just have to contact us
#                 existing_record = cur.execute(
#                     """
#                     select intermediary_uid
#                         , intermediary_name
#                         , intermediary_address
#                         , contact
#                     from reference.intermediary
#                     where intermediary_name = %(intermediary_name)s
#                         and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
#                         and intermediary_address ->> 'canonical' = %(canonical)s;
#                     """,
#                     {
#                         "intermediary_name": self.name,
#                         "zip": self.address.zip,
#                         "canonical": self.address.canonical,
#                     },
#                 ).fetchone()
#                 if existing_record:
#                     # if one exists, return the existing record silently
#                     # this is not a security risk; it's not a user, just a third party
#                     self._uid = existing_record["intermediary_uid"]
#                     self.name = existing_record["intermediary_name"]
#                     self.address = address.Address(
#                         **existing_record["intermediary_address"]
#                     )
#                     self.contact = existing_record["contact"]
#                     return

#                 self._uid = f"int_{KsuidMs()}"
#                 cur.execute(
#                     """
#                     insert into reference.intermediary (
#                           intermediary_uid
#                         , intermediary_name
#                         , intermediary_address
#                         , contact
#                     )
#                     values (%(uid)s, %(name)s, %(address)s, %(contact)s);
#                     """,
#                     {"uid": self.uid, **dict(db.jsonize(self))},
#                 )
#         return

#     @property
#     def uid(self):
#         return self._uid


# class RequestIntermediary(base.PavoBase):
#     """If UID is not supplied, name and address are required."""

#     uid: Optional[str]
#     name: Optional[str]
#     address: Optional[address.Address]
#     contact: Optional[Contact]
#     placement: Optional[int] = 1  # numbering starts from the agent

#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # if UID, populate remaining fields from DB
#                 if self.uid:
#                     properties = cur.execute(
#                         "select * from reference.intermediary where intermediary_uid = %(intermediary_uid)s",
#                         {"intermediary_uid": self.uid},
#                     ).fetchone()
#                     if properties is None:
#                         raise ValueError(f"intermediary '{self.uid}' not found")

#                     self.name = properties["intermediary_name"]
#                     self.address = address.Address(**properties["intermediary_address"])
#                     self.contact = properties["contact"]
#                     return

#                 # if no UID, populate all fields from name and address
#                 # currently must be an exact match on name and address (canonical form and first 5 of zip)
#                 # if multiple matches, uses first match returned
#                 # when a match is found, if any fields don't match what's in the DB they are overwritten
#                 # nothing new is written *to* the database
#                 # TODO LATER make this more forgiving, or just consider this flow
#                 properties = cur.execute(
#                     """
#                     select intermediary_uid
#                         , intermediary_name
#                         , intermediary_address
#                         , contact
#                     from reference.intermediary
#                     where intermediary_name = %(intermediary_name)s
#                         and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
#                         and intermediary_address ->> 'canonical' = %(canonical)s;
#                     """,
#                     {
#                         "intermediary_name": self.name,
#                         "zip": self.address.zip,
#                         "canonical": self.address.canonical,
#                     },
#                 ).fetchone()
#                 if not properties:
#                     raise ValueError(
#                         "no intermediary or general agency found"
#                         f" with name '{self.name}'"
#                         f" and address '{self.address.json(indent=4)}'"
#                     )

#                 self.uid = properties["intermediary_uid"]
#                 self.name = properties["intermediary_name"]
#                 self.address = address.Address(**properties["intermediary_address"])
#                 self.contact = properties["contact"]
#         return


# class ResponseIntermediary(base.PavoBase):
#     uid: str
#     name: str
#     address: address.Address
#     contact: Optional[Contact]
#     placement: Optional[int]  # skip for POST responses (resource creation)

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["uid"] = obj.uid
#         return cls(**d)


# class BaseGeneralAgency(base.PavoBase):
#     """A licensed entity with one or more agencies.
#     Any of the GA's agencies can use Pavo; our primary relationship is with the GA itself.
#     Be sure to add the agency via the `/agency` endpoint, and include yourself as the GA.
#     """

#     # all fields are required
#     name: str
#     address: address.Address
#     contact: ReachableContact
#     shortName: str

#     @validator("shortName")
#     def short_name_is_valid(cls, v):
#         if not re.match(r"[a-z0-9_]{1,32}", v):
#             raise ValueError(
#                 f"GA short name '{v}' must be at most 32 characters "
#                 "and made up of only lowercase letters, numbers, and underscores."
#             )

#         return v


# class NewGeneralAgency(BaseGeneralAgency):
#     _uid: str = PrivateAttr()

#     def __init__(self, **data):
#         super().__init__(**data)
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # check for pre-existing exact match before inserting a new record
#                 # NOTE we do *not* check the contact info
#                 # we also don't have a PATCH for that; they just have to contact us
#                 existing_record = cur.execute(
#                     """
#                     select intermediary_uid
#                         , intermediary_name
#                         , intermediary_address
#                         , contact
#                     from reference.intermediary
#                     where intermediary_name = %(intermediary_name)s
#                         and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
#                         and intermediary_address ->> 'canonical' = %(canonical)s;
#                     """,
#                     {
#                         "intermediary_name": self.name,
#                         "zip": self.address.zip,
#                         "canonical": self.address.canonical,
#                     },
#                 ).fetchone()
#                 if existing_record:
#                     # if a record exists, check the contact information
#                     new_contact, existing_contact = (
#                         self.contact,
#                         existing_record["contact"],
#                     )
#                     if existing_contact:
#                         # if the existing contact is a full ReachableContact, adopt that
#                         if all(
#                             f in existing_contact for f in ["name", "phone", "email"]
#                         ):
#                             new_contact = ReachableContact(**existing_contact)
#                         # otherwise, actually update the existing contact, as long as there are no conflicts
#                         else:
#                             conflicts = [
#                                 k
#                                 for k, v in existing_contact.items()
#                                 if v is not None and v != getattr(new_contact, k)
#                             ]
#                             if not len(conflicts):
#                                 cur.execute(
#                                     """
#                                     update reference.intermediary
#                                     set contact = %(contact)s
#                                     where intermediary_uid = %(intermediary_uid)s;
#                                     """,
#                                     {
#                                         "intermediary_uid": existing_record[
#                                             "intermediary_uid"
#                                         ],
#                                         "contact": self.contact.json(),
#                                     },
#                                 )
#                                 # if there *are* conflicts, raise an error
#                             else:
#                                 raise ValueError(
#                                     f"contact given ({new_contact.json()}) "
#                                     "conflicts with contact on file for that entity "
#                                     f"(intermediary UID {existing_record['intermediary_uid']}, "
#                                     f"contact {json.dumps(existing_contact)})\n"
#                                     f"the following fields do not match: {json.dumps(conflicts)}"
#                                 )

#                     # then check if a corresponding GA record already exists for the intermediary record
#                     ga_record = cur.execute(
#                         """
#                         select * from reference.general_agency
#                         where intermediary_uid = %(intermediary_uid)s;
#                         """,
#                         existing_record,
#                     ).fetchone()
#                     # if a GA record exists, return the existing record silently in test environments
#                     # or fail in production; we do not want to return other GAs' UIDs
#                     if ga_record:
#                         if os.environ.get("PRODUCTION"):
#                             raise ValueError(
#                                 f"general agency already exists: {self.json(indent=4)}"
#                             )

#                         self._uid = ga_record["ga_uid"]
#                         self.name = existing_record["intermediary_name"]
#                         self.address = address.Address(
#                             **existing_record["intermediary_address"]
#                         )
#                         self.contact = new_contact
#                         self.shortName = ga_record["short_name"]
#                         return

#                     # otherwise, add a GA record to go with the intermediary record
#                     # and return the new record
#                     # but check first that the shortname is unique
#                     short_name_record = cur.execute(
#                         """
#                         select *
#                         from reference.general_agency
#                         where short_name = %(shortName)s;
#                         """,
#                         {"shortName": self.shortName},
#                     ).fetchone()
#                     if short_name_record:
#                         raise ValueError(f"shortName '{self.shortName}' already in use")

#                     self._uid = f"ga_{KsuidMs()}"
#                     cur.execute(
#                         """
#                         insert into reference.general_agency (ga_uid, intermediary_uid, short_name)
#                         values (%(uid)s, %(intermediary_uid)s, %(shortName)s);
#                         """,
#                         {
#                             "uid": self.uid,
#                             "intermediary_uid": existing_record["intermediary_uid"],
#                             "shortName": self.shortName,
#                         },
#                     )
#                     return

#                 # if no existing intermediary record, create that along with a corresponding GA record
#                 # and return the new record
#                 # but check first that the shortname is unique
#                 short_name_record = cur.execute(
#                     """
#                     select *
#                     from reference.general_agency
#                     where short_name = %(shortName)s;
#                     """,
#                     {"shortName": self.shortName},
#                 ).fetchone()
#                 if short_name_record:
#                     raise ValueError(f"shortName '{self.shortName}' already in use")

#                 self._uid = f"ga_{KsuidMs()}"
#                 intermediary_uid = f"int_{KsuidMs()}"
#                 db_dict = {
#                     "ga_uid": self.uid,
#                     "intermediary_uid": intermediary_uid,
#                     **dict(db.jsonize(self)),
#                 }
#                 cur.execute(
#                     """
#                     insert into reference.intermediary (
#                           intermediary_uid
#                         , intermediary_name
#                         , intermediary_address
#                         , contact
#                     )
#                     values (
#                           %(intermediary_uid)s
#                         , %(name)s
#                         , %(address)s
#                         , %(contact)s
#                     );
#                     """,
#                     db_dict,
#                 )
#                 cur.execute(
#                     """
#                     insert into reference.general_agency (
#                           ga_uid
#                         , intermediary_uid
#                         , short_name
#                     )
#                     values (
#                           %(ga_uid)s
#                         , %(intermediary_uid)s
#                         , %(shortName)s
#                     );
#                     """,
#                     db_dict,
#                 )
#         return

#     @property
#     def uid(self):
#         return self._uid


# class ResponseGeneralAgency(base.PavoBase):
#     uid: str
#     name: str
#     address: address.Address
#     contact: Optional[Contact]
#     shortName: str

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["uid"] = obj.uid
#         return cls(**d)


# class PolicyLevelFee(base.PavoBase):
#     type: PolicyLevelFeeType
#     amount: Optional[decimal.Decimal] = 0
#     _financed: bool = PrivateAttr()

#     class Config:
#         schema_extra = {
#             "example": {
#                 "type": "Policy Fee",
#                 "amount": 20,
#             }
#         }

#     @validator("amount")
#     def amount_is_zero_or_positive(cls, v, values):
#         if v is None:
#             return 0

#         if v < 0:
#             raise ValueError(
#                 f"Fee amount ({v} for {values['type']}) cannot be less than zero."
#             )

#         return v

#     def __init__(self, **data):
#         super().__init__(**data)
#         # _financed is currently set via overall rules
#         # rules could vary by provider in the future, but we do not expect this
#         self._financed = self.type == PolicyLevelFeeType.TAX_STAMP_FEE
#         return

#     @property
#     def financed(self):
#         return self._financed


# class PolicyLevelFeeQuote(base.PavoBase):
#     type: PolicyLevelFeeType
#     amount: decimal.Decimal
#     financed: bool

#     class Config:
#         schema_extra = {
#             "example": {"type": "Policy Fee", "amount": 20, "financed": False}
#         }

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["financed"] = obj.financed
#         return cls(d)


# class ApplicationLevelFee(base.PavoBase):
#     type: ApplicationLevelFeeType
#     amount: Optional[decimal.Decimal] = 0
#     _financed: bool = PrivateAttr()

#     class Config:
#         schema_extra = {"example": {"type": "Setup Fee", "amount": 0}}

#     def amount_is_zero_or_positive(cls, v, values):
#         if v is None:
#             return 0

#         if v < 0:
#             raise ValueError(
#                 f"Fee amount ({v} for {values['type']}) cannot be less than zero."
#             )

#         return v

#     def __init__(self, **data):
#         super().__init__(**data)
#         # _financed is currently set via overall rules
#         # the rule is that application-level fees are not financed :)
#         # rules could vary by provider in the future, but we do not expect this
#         self._financed = False
#         return

#     @property
#     def financed(self):
#         return self._financed


# class ApplicationLevelFeeQuote(base.PavoBase):
#     type: ApplicationLevelFeeType
#     amount: decimal.Decimal
#     financed: bool

#     class Config:
#         schema_extra = {
#             "example": {"type": "Setup Fee", "amount": 0, "financed": False}
#         }

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["financed"] = obj.financed
#         return cls(d)


# class PatchPolicy(BasePolicy):
#     uid: str
#     carrier: Optional[RequestCarrier]
#     intermediaries: Optional[list[RequestIntermediary]]
#     fees: Optional[list[PolicyLevelFee]]

#     @validator("intermediaries")
#     def intermediaries_numbered(cls, v):
#         return validate_intermediary_numbering(v)

#     @validator("fees")
#     def no_duplicate_fee_types(cls, v):
#         return validate_fee_types(v, level="policy")

#     def __init__(self, **data):
#         super().__init__(**data)
#         skip_db = ["uid", "carrier", "intermediaries", "lob", "fees"]
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = cur.execute(
#                     # TODO test; SQL dialects can be squirrely about aliases and asterisks
#                     """
#                     select p.*
#                         , (app.carrier_uid is not null) as application_has_carrier
#                         , (ag.ga_uid is not null) as has_ga
#                         , l.lob_name
#                     from funnel.policy p
#                         left join reference.lob l
#                             on p.lob_uid = l.lob_uid
#                         left join funnel.application app
#                             on p.application_uid = app.application_uid
#                         left join reference.agency ag
#                             on app.agency_uid = ag.agency_uid
#                     where policy_uid = %(uid)s;
#                     """,
#                     {"uid": self.uid},
#                 ).fetchone()
#                 if not existing_record:
#                     raise ValueError(f"policy '{self.uid}' does not exist")

#                 # update any fields included
#                 # TODO currently handled as several UPDATE statements;
#                 # might one dynamic query be almost as easy, making all the updates at once?
#                 # would it be more performant?
#                 self._application_uid = existing_record["application_uid"]
#                 self._has_ga = existing_record["has_ga"]
#                 # NOTE I don't entirely understand how
#                 # but existing_record["please_verify"] is already a list, not a JSON string
#                 self._pleaseVerify = existing_record["please_verify"]
#                 something_new_verified = False
#                 # if carrier is same as application, leave it at the application level
#                 # only even check the carrier if carrierSameAsApplication is false or omitted
#                 if self.carrierSameAsApplication:
#                     # carrier must be set at the application level
#                     # NOTE no need to check existing_record["carrier_same_as_application"]
#                     # b/c if that is true, we'd have already checked when it was set
#                     if not existing_record["application_has_carrier"]:
#                         raise ValueError(
#                             "policy carrier is said to be same as application level, "
#                             "but carrier is not set at the application level"
#                         )

#                     # if the carrier *is* set at the application level,
#                     # remove it at the policy level
#                     self.carrier = None
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_same_as_application = true
#                             , carrier_uid = null
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     )
#                 elif self.carrier:
#                     # if user is updating the carrier, change it in the DB
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_uid = %(carrier_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "carrier_uid": self.carrier.uid},
#                     )
#                 elif existing_record["carrier_uid"]:
#                     # if there was a carrier set before, set it here as well
#                     self.carrier = RequestCarrier(uid=existing_record["carrier_uid"])
#                 # with intermediaries, if it's "same as application" but the application doesn't have any,
#                 # that's actually fine
#                 if self.intermediariesSameAsApplication:
#                     # intermediaries are ignored when same as application
#                     self.intermediaries = None
#                     # NOTE deleting leaves holes in the numbering, and I'm AOK with that
#                     cur.execute(
#                         """
#                         -- update policy table
#                         update funnel.policy
#                         set intermediaries_same_as_application = true
#                         where policy_uid = %(uid)s;
#                         -- update policy-intermediary table
#                         delete from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     )
#                 elif self.intermediaries:
#                     max_intermediaries = 1 if self.has_ga else 2
#                     if len(self.intermediaries) > max_intermediaries:
#                         raise ValueError(
#                             "policy cannot list more than 2 intermedaries, "
#                             "or 1 if the agency connects to Pavo through a GA"
#                         )

#                     # NOTE that deleting and re-inserting leaves holes in the numbering, and I'm AOK with that
#                     cur.execute(
#                         """
#                         delete from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "intermediary_uid": self.intermediary.uid},
#                     )
#                     for intermediary in self.intermediaries:
#                         cur.execute(
#                             """
#                             insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
#                             values (%(uid)s, %(intermediary_uid)s, %(placement)s);
#                             """,
#                             {
#                                 "uid": self.uid,
#                                 "intermediary_uid": intermediary.uid,
#                                 "placement": intermediary.placement,
#                             },
#                         )
#                 else:
#                     existing_intermediaries = cur.execute(
#                         """
#                         select * from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     ).fetchall()
#                     if len(existing_intermediaries) and not self.intermediaries:
#                         self.intermediaries = [
#                             RequestIntermediary(
#                                 uid=intermediary["intermediary_uid"],
#                                 placement=intermediary["placement"],
#                             )
#                             for intermediary in existing_intermediaries
#                         ]
#                 if self.lob_uid:
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set lob_uid = %(lob_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "lob_uid": self.lob_uid},
#                     )
#                 else:
#                     self.lob = existing_record["lob_name"]
#                     self._lob_uid = existing_record["lob_uid"]
#                 # TODO how does a caller say "oh I didn't mean to add fees; let me use a PATCH to set them to None"?
#                 # this question may go for other fields as well
#                 # there's also no way to unset one of the "defaulted" fields, and add it back to "pleaseVerify"
#                 # but I'm not aprticularly worried about that one at the moment.
#                 if self.fees:
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set fees = %(fees)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {
#                             "uid": self.uid,
#                             "fees": "["
#                             + ",".join([fee.json() for fee in self.fees])
#                             + "]",
#                         },
#                     )
#                 elif existing_record["fees"]:
#                     self.fees = [
#                         # NOTE again surprised that it's already a list
#                         # and not a JSON dump of a list
#                         PolicyLevelFee(**fee)
#                         for fee in existing_record["fees"]
#                     ]
#                 for f in self.__fields__.keys():
#                     if f in skip_db:
#                         # skip it: irrelevant, or already set above
#                         continue
#                     v = getattr(self, f)
#                     field = db.camel_to_snake(f)
#                     if v is None:
#                         # was not set in this patch; add it to the object and move on
#                         setattr(self, f, existing_record[field])
#                         continue
#                     if f in self.defaults:
#                         # was set in this patch and now no longer needs verification
#                         self._pleaseVerify.remove(f)
#                         something_new_verified = True
#                     # was set in this patch; add it to the database
#                     cur.execute(
#                         sql.SQL(
#                             """
#                             update funnel.policy
#                             set {field} = %(value)s
#                             where policy_uid = %(uid)s;
#                             """
#                         ).format(field=sql.Identifier(field)),
#                         {"uid": self.uid, "value": v},
#                     )
#                 if something_new_verified:
#                     if not len(self.pleaseVerify):
#                         self._pleaseVerify = None
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set please_verify = %(pleaseVerify)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {
#                             "uid": self.uid,
#                             "pleaseVerify": None
#                             if not self.pleaseVerify
#                             else json.dumps(self.pleaseVerify),
#                         },
#                     )
#                     application_please_verify = (
#                         cur.execute(
#                             """
#                             select please_verify
#                             from funnel.application
#                             where application_uid = %(application_uid)s;
#                             """,
#                             {"application_uid": self.application_uid},
#                         ).fetchone()["please_verify"]
#                         or {}
#                     )
#                     if not self.pleaseVerify:
#                         application_please_verify.pop(f"/policy/{self.uid}", None)
#                     else:
#                         application_please_verify[
#                             f"/policy/{self.uid}"
#                         ] = self._pleaseVerify
#                     cur.execute(
#                         """
#                         update funnel.application
#                         set please_verify = %(application_please_verify)s
#                         where application_uid = %(application_uid)s;
#                         """,
#                         {
#                             "application_uid": self.application_uid,
#                             "application_please_verify": None
#                             if not len(application_please_verify)
#                             else json.dumps(application_please_verify),
#                         },
#                     )
#         return


# class ResponseApplication(base.PavoBase):
#     # keeping uid for response.
#     uid: str
#     # notice that we are adding "_uid" to the end there. make this change throughout.
#     # also for all DTOs remember to alias them with camelCase
#     # and for acronyms like UID we'll make it all uppercase, not like partnerUid
#     partner_uid: Optional[
#         str
#     ]  # in today's code, this is the partner *name*. we want it to be the partner *uid*, throughout the application classes. STILL OPTIONAL.
#     agency_uid: str  # as before this is the UID. required.
#     type: Literal["Commercial", "Personal"]
#     # likely, as long as Edin doesn't veto, change insured to insured_uid
#     # and then make a whole new call as part of the process: POST /insured
#     # this would need to be added to the docs and to the Dais sample flows
#     # and it would happen earlier in the application flow
#     insured: ResponseInsured
#     carrier: Optional[ResponseCarrier]
#     intermediaries: Optional[list[ResponseIntermediary]]
#     policies: list[ResponsePolicy]
#     abandoned: Optional[bool]
#     verified: bool
#     pleaseVerify: Optional[dict]  # we changed this to snake case, alias to camel
#     # TODO asdf add quotes!

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["uid"] = obj.uid
#         d["partner"] = obj.partner
#         d["partner_uid"] = obj.partner_uid
#         d["ga"] = obj.ga
#         d["verified"] = not any(len(v) for v in (obj.pleaseVerify or {}).values())
#         d["pleaseVerify"] = obj.pleaseVerify
#         d["agency"] = obj.agency
#         d["type"] = obj.type
#         d["insured"] = obj.insured
#         # TODO do we want to keep these carrier and intermediary blocks?
#         # are they needed?
#         if obj.carrier:
#             d["carrier"] = ResponseCarrier(**obj.carrier.dict())
#         if obj.intermediaries:
#             d["intermediaries"] = [
#                 ResponseIntermediary(**intermediary.dict())
#                 for intermediary in obj.intermediaries
#             ]
#         d["policies"] = [
#             # TODO the "or" should not be possible here!
#             # fix this as we refactor
#             ResponsePolicy.create_response(policy)
#             for policy in (obj.policies or [])
#         ]
#         response = cls(**d)
#         return response


# def validate_intermediary_numbering(intermediaries: Optional[list] = None) -> list:
#     if intermediaries is None:
#         return []
#     placements = sorted([intermediary.placement for intermediary in intermediaries])
#     if placements == list(range(1, placements[-1] + 1)):
#         return intermediaries
#     else:
#         raise ValueError(
#             "multiple intermediaries should be numbered sequentially from 1"
#         )


import re
from typing import Optional


def validate_fee_types(
    fees: Optional[list] = None, level: Optional[str] = "application"
) -> list:
    if fees is None:
        return []
    assert level in ["application", "policy"]
    fee_types = [fee.type for fee in fees]
    if len(set(fee_types)) == len(fee_types):
        return fees
    raise ValueError(f"each {level}-level fee type can be used only once per {level}")


# # TODO currently phone validation is US-only
# # US area codes cannot start with 0 or 1 (https://en.wikipedia.org/wiki/Category:Area_codes_in_the_United_States)
# # this takes any format at all: parens, dashes, periods, spaces.
# # it only has to have 10 digits grouped as 3-3-4.
re_phone = re.compile(r".*([2-9]\d{2}).*(\d{3}).*(\d{4})")


def validate_phone(
    phone: Optional[str], type: Optional[str] = "phone"
) -> Optional[str]:
    if phone is None:
        return phone

    m = re_phone.match(phone)
    if m is None:
        # e.g. type can also be "fax"
        raise ValueError(
            f"{type} # {phone} must have 10 digits in groups of 3, 4, and 4, respectively, and cannot start with a zero or one"
        )

    # this is a standard, legible format for US phone numbers
    return "({0}) {1}-{2}".format(*m.groups())
