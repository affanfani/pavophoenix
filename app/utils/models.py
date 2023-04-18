# TODO Quote, QuoteTerms, PolicyQuote, PatchQuote, ResponseAgreement
# NOTE we *could*, when working with policies and applications,
# capture the intermediary_uid of any general agency on the app,
# and then throw an informative error if they try to include the GA as an intermediary
# but that's more work that might not even be useful, and I just want to get this done.

import decimal, re, json, os
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import EmailStr, validator, PrivateAttr
from typing import Optional, Literal, Any
from enum import Enum
from datetime import date
from . import address, db
from .io import PavoBase
from ksuid import KsuidMs

# NOTE the code where I check the number of intermediaries... this may not be universal for all providers ever.
# (some may allow more... if we even care lol.) we can revisit this later.
# TODO consider FastAPI "response model": https://fastapi.tiangolo.com/tutorial/response-model/
# see https://stackoverflow.com/a/65907609 for inspiration on subclass structure
# request and response types are split out even if they could be collapsed as the same
# this way we don't waste time with CRUD operations when we're simply marshaling return values

context = decimal.getcontext()
context.rounding = decimal.ROUND_HALF_UP


# TODO: consider removing any fee types that don't apply,
# so they don't show up in the docs
class PolicyLevelFeeType(str, Enum):
    POLICY_FEE = "Policy Fee"
    TAX_STAMP_FEE = "Tax or Stamp Fee"
    BPOKER_FEE = "Broker Fee"
    INSPECTION_FEE = "Inspection Fee"


class ApplicationLevelFeeType(str, Enum):
    SETUP_FEE = "Setup Fee"
    DOC_STAMP_FEE = "Doc or Stamp Fee"


class Contact(PavoBase):
    name: Optional[str]
    phone: Optional[str]
    fax: Optional[str]
    email: Optional[EmailStr]

    class Config:
        # TODO move examples to actual API endpoints
        schema_extra = {
            "example": {
                "name": "Philip Sherman",
                "phone": "(202) 555-1212",
                "fax": "(202) 555-1212",
                "email": "p.sherman@42wallabyway.com",
            }
        }

    @validator("phone")
    def check_phone(cls, v):
        return validate_phone(v)

    @validator("fax")
    def check_fax(cls, v):
        return validate_phone(v, type="fax")

    @validator("email")
    def check_email(cls, v):
        return v.lower()


class ReachableContact(Contact):
    """Name, phone, and email are required for agencies and insureds.
    Contact info for other entities is sometimes spotty."""

    name: str
    phone: str
    email: EmailStr


class BaseInsured(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    dba: Optional[str]
    addresses: Optional[address.InsuredAddresses]
    contact: Optional[ReachableContact]


class RequestInsured(BaseInsured):
    # name, addresses, and contact are all required if no UID,
    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, pull the record from the DB if it exists
                # and overrwrite any other values on the insured with what you find
                if self.uid:
                    existing_record = cur.execute(
                        """
                        select * from reference.insured
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    ).fetchone()
                    if not existing_record:
                        raise ValueError(f"insured '{self.uid}' does not exist")

                    self.name = existing_record["insured_name"]
                    self.dba = existing_record["dba"]
                    self.addresses = address.InsuredAddresses(
                        **existing_record["addresses"]
                    )
                    self.contact = ReachableContact(**existing_record["contact"])
                    return

                # if no UID, require name, addresses, and contact
                if (not self.name) or (not self.addresses) or (not self.contact):
                    raise ValueError(
                        "name, addresses, and contact are required for new insureds. "
                        "for existing insureds, supply the UID."
                    )

                # if all 3, check for an exact match in the DB (name, DBA, business + risk addresses)
                # reasoning: I really don't want to keep proliferating insured IDs if they forget to include it,
                # and in my estimation so far there's no harm in returning a UID (as with carriers and intermediaries)
                # we add risk address because otherwise if multiple applications were submitted for different risk addresses,
                # all but the first risk address would be written over.
                # NOTE this also means that technically an insured UID and record refer to an insured/risk address combo.
                # TODO! there could be a lot of rethinking here. what if an insured wants to bundle multiple policies from different risk addresses?
                existing_record = cur.execute(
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
                        "business_zip": self.addresses.business.zip,
                        "business_canonical": self.addresses.business.canonical,
                        "risk_zip": self.addresses.risk.zip,
                        "risk_canonical": self.addresses.risk.canonical,
                    },
                ).fetchone()
                if existing_record:
                    self.uid = existing_record["insured_uid"]
                    self.name = existing_record["insured_name"]
                    self.dba = existing_record["dba"]
                    self.addresses = address.InsuredAddresses(
                        existing_record["addresses"]
                    )
                    self.contact = ReachableContact(**existing_record["contact"])
                    return

                # if no match, generate a new UID and add a record to the DB
                self.uid = f"insd_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.insured (
                          insured_uid
                        , insured_name
                        , dba
                        , addresses
                        , contact
                    )
                    values (
                          %(uid)s
                        , %(name)s
                        , %(dba)s
                        , %(addresses)s
                        , %(contact)s
                    );
                    """,
                    dict(db.jsonize(self)),
                )
        return


class PatchInsured(BaseInsured):
    uid: str

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    """
                    select insured_uid from reference.insured
                    where insured_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"insured '{self.uid}' does not exist")

                # update any fields included
                if self.name:
                    cur.execute(
                        """
                        update reference.insured
                        set insured_name = %(name)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "name": self.name},
                    )
                if self.dba:
                    cur.execute(
                        """
                        update reference.insured
                        set dba = %(dba)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "dba": self.dba},
                    )
                if self.addresses:
                    cur.execute(
                        """
                        update reference.insured
                        set addresses = %(addresses)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "addresses": self.addresses.json()},
                    )
                if self.contact:
                    cur.execute(
                        """
                        update reference.insured
                        set contact = %(contact)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "contact": self.contact.json()},
                    )
                # fill out remaining fields to return updated record
                updated_record = cur.execute(
                    """
                    select * from reference.insured
                    where insured_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                self.name = updated_record["insured_name"]
                self.dba = updated_record["dba"]
                self.addresses = address.InsuredAddresses(**updated_record["addresses"])
                self.contact = ReachableContact(**updated_record["contact"])
        return


class ResponseInsured(BaseInsured):
    # ResponseInsured is not technically needed; UID is already present, and not as a PrivateAttr.
    # (so we can just return a BaseInsured)
    # I maintain the Request/Response structure for parallelism
    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        return cls(**d)


class NewAgency(PavoBase):
    name: str
    addresses: address.EntityAddresses
    contact: ReachableContact
    generalAgency: Optional[str]
    _uid: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check for pre-existing exact match before inserting a new record
                # NOTE we do *not* check the contact info or the mailing address
                # we also don't have a PATCH for those; they just have to contact us
                existing_record = cur.execute(
                    """
                    select * from reference.agency
                    where agency_name = %(agency_name)s
                        and ga_uid = %(ga_uid)s
                        and left(addresses #>> '{business, zip}', 5) = left(%(zip)s, 5)
                        and addresses #>> '{business, canonical}' = %(canonical)s;
                    """,
                    {
                        "agency_name": self.name,
                        "ga_uid": self.generalAgency,
                        "zip": self.addresses.business.zip,
                        "canonical": self.addresses.business.canonical,
                    },
                ).fetchone()
                # if one exists, return the existing record silently in test environments
                # or fail in production; we do not want to return other GAs' UIDs
                if existing_record:
                    if os.environ.get("PRODUCTION"):
                        raise ValueError(
                            f"agency already exists: {self.json(indent=4)}"
                        )
                    self._uid = existing_record["agency_uid"]
                    self.name = existing_record["agency_name"]
                    self.addresses = address.EntityAddresses(
                        **existing_record["addresses"]
                    )
                    self.contact = existing_record["contact"]
                    self.generalAgency = existing_record["ga_uid"]
                    return

                # otherwise, add an agency record and return the new record
                self._uid = f"agcy_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.agency (
                          agency_uid
                        , agency_name
                        , addresses
                        , contact
                        , ga_uid
                    )
                    values (
                          %(uid)s
                        , %(name)s
                        , %(addresses)s
                        , %(contact)s
                        , %(generalAgency)s
                    );
                    """,
                    {"uid": self.uid, **dict(db.jsonize(self))},
                )
        return

    @property
    def uid(self):
        return self._uid


class ResponseAgency(PavoBase):
    uid: str
    name: str
    addresses: address.EntityAddresses
    contact: ReachableContact
    generalAgency: Optional[str]

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)


class NewCarrier(PavoBase):
    name: str
    naicCode: str
    address: address.Address
    _uid: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check for pre-existing exact match before inserting a new record
                # we check for a NAIC code match, or if not, an exact name/address match
                existing_record = cur.execute(
                    """
                    select carrier_uid
                        , carrier_name
                        , naic_code
                        , carrier_address
                    from reference.carrier
                    where naic_code = %(naic_code)s
                        or (
                                carrier_name = %(carrier_name)s
                            and left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
                            and carrier_address ->> 'canonical' = %(canonical)s
                        );
                    """,
                    {
                        "naic_code": self.naicCode,
                        "carrier_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if existing_record:
                    # if one exists, return the existing record silently
                    self._uid = existing_record["carrier_uid"]
                    self.name = existing_record["carrier_name"]
                    self.naicCode = existing_record["naic_code"]
                    self.address = existing_record["carrier_address"]
                    return

                self._uid = f"car_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.carrier (
                          carrier_uid
                        , carrier_name
                        , naic_code
                        , carrier_address
                    )
                    values (%(uid)s, %(name)s, %(naicCode)s, %(address)s);
                    """,
                    {"uid": self.uid, **dict(db.jsonize(self))},
                )
        return

    @property
    def uid(self):
        return self._uid


class RequestCarrier(PavoBase):
    """If UID is not supplied, name is required along with either NAIC code or address."""

    uid: Optional[str]
    name: Optional[str]
    naicCode: Optional[str]
    address: Optional[address.Address]

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, populate remaining fields from DB
                if self.uid:
                    properties = cur.execute(
                        "select * from reference.carrier where carrier_uid = %(carrier_uid)s",
                        {"carrier_uid": self.uid},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(f"carrier '{self.uid}' not found")
                    self.name = properties["carrier_name"]
                    self.naicCode = properties["naic_code"]
                    self.address = address.Address(**properties["carrier_address"])
                    return

                if (not self.name) or ((not self.naicCode) and (not self.address)):
                    raise ValueError(
                        "if not including a carrier UID, must include a name and either NAIC code or address."
                    )

                # if NAIC code, populate remaining fields from first match
                if self.naicCode:
                    properties = cur.execute(
                        """
                        select * from reference.carrier
                        where carrier_name = %(name)s
                            and naic_code = %(naicCode)s;
                        """,
                        {"name": self.name, "naicCode": self.naicCode},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(
                            f"NAIC code '{self.naicCode}' not found for carrier '{self.name}'"
                        )

                    self.uid = properties["carrier_uid"]
                    self.address = address.Address(**properties["carrier_address"])
                    return

                # if address, populate remaining fields from database
                # currently must be an exact match on name and address (canonical form and first 5 of zip)
                # if multiple matches, uses first match returned
                # when a match is found, if any fields don't match what's in the DB they are overwritten
                # nothing new is written *to* the database
                # TODO LATER make this more forgiving, or just consider this flow
                properties = cur.execute(
                    """
                    select carrier_uid
                        , carrier_name
                        , naic_code
                        , carrier_address
                    from reference.carrier
                    where carrier_name = %(carrier_name)s
                        and left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and carrier_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "carrier_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if not properties:
                    raise ValueError(
                        "no carrier found"
                        f" with name '{self.name}'"
                        f" and address '{self.address.json(indent=4)}'"
                    )

                self.uid = properties["carrier_uid"]
                self.name = properties["carrier_name"]
                self.naicCode = properties["naic_code"]
                self.address = address.Address(**properties["carrier_address"])
        return


class ResponseCarrier(PavoBase):
    uid: str
    name: str
    naicCode: Optional[str]  # not making naicCode required for now
    address: address.Address

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)


class NewIntermediary(PavoBase):
    """Intermediaries are any entities that stand between the carrier and the retail agent:
    MGA, wholesaler, non-retail broker, etc."""

    name: str
    address: address.Address
    contact: ReachableContact
    _uid: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check for pre-existing exact match before inserting a new record
                # NOTE we do *not* check the contact info
                # we also don't have a PATCH for that; they just have to contact us
                existing_record = cur.execute(
                    """
                    select intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    from reference.intermediary
                    where intermediary_name = %(intermediary_name)s
                        and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and intermediary_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "intermediary_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if existing_record:
                    # if one exists, return the existing record silently
                    # this is not a security risk; it's not a user, just a third party
                    self._uid = existing_record["intermediary_uid"]
                    self.name = existing_record["intermediary_name"]
                    self.address = address.Address(
                        **existing_record["intermediary_address"]
                    )
                    self.contact = existing_record["contact"]
                    return

                self._uid = f"int_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.intermediary (
                          intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    )
                    values (%(uid)s, %(name)s, %(address)s, %(contact)s);
                    """,
                    {"uid": self.uid, **dict(db.jsonize(self))},
                )
        return

    @property
    def uid(self):
        return self._uid


class RequestIntermediary(PavoBase):
    """If UID is not supplied, name and address are required."""

    uid: Optional[str]
    name: Optional[str]
    address: Optional[address.Address]
    contact: Optional[Contact]
    placement: Optional[int] = 1  # numbering starts from the agent

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, populate remaining fields from DB
                if self.uid:
                    properties = cur.execute(
                        "select * from reference.intermediary where intermediary_uid = %(intermediary_uid)s",
                        {"intermediary_uid": self.uid},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(f"intermediary '{self.uid}' not found")

                    self.name = properties["intermediary_name"]
                    self.address = address.Address(**properties["intermediary_address"])
                    self.contact = properties["contact"]
                    return

                # if no UID, populate all fields from name and address
                # currently must be an exact match on name and address (canonical form and first 5 of zip)
                # if multiple matches, uses first match returned
                # when a match is found, if any fields don't match what's in the DB they are overwritten
                # nothing new is written *to* the database
                # TODO LATER make this more forgiving, or just consider this flow
                properties = cur.execute(
                    """
                    select intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    from reference.intermediary
                    where intermediary_name = %(intermediary_name)s
                        and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and intermediary_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "intermediary_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if not properties:
                    raise ValueError(
                        "no intermediary or general agency found"
                        f" with name '{self.name}'"
                        f" and address '{self.address.json(indent=4)}'"
                    )

                self.uid = properties["intermediary_uid"]
                self.name = properties["intermediary_name"]
                self.address = address.Address(**properties["intermediary_address"])
                self.contact = properties["contact"]
        return


class ResponseIntermediary(PavoBase):
    uid: str
    name: str
    address: address.Address
    contact: Optional[Contact]
    placement: Optional[int]  # skip for POST responses (resource creation)

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)


class BaseGeneralAgency(PavoBase):
    """A licensed entity with one or more agencies.
    Any of the GA's agencies can use Pavo; our primary relationship is with the GA itself.
    Be sure to add the agency via the `/agency` endpoint, and include yourself as the GA.
    """

    # all fields are required
    name: str
    address: address.Address
    contact: ReachableContact
    shortName: str

    @validator("shortName")
    def short_name_is_valid(cls, v):
        if not re.match(r"[a-z0-9_]{1,32}", v):
            raise ValueError(
                f"GA short name '{v}' must be at most 32 characters "
                "and made up of only lowercase letters, numbers, and underscores."
            )

        return v


class NewGeneralAgency(BaseGeneralAgency):
    _uid: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check for pre-existing exact match before inserting a new record
                # NOTE we do *not* check the contact info
                # we also don't have a PATCH for that; they just have to contact us
                existing_record = cur.execute(
                    """
                    select intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    from reference.intermediary
                    where intermediary_name = %(intermediary_name)s
                        and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and intermediary_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "intermediary_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if existing_record:
                    # if a record exists, check the contact information
                    new_contact, existing_contact = (
                        self.contact,
                        existing_record["contact"],
                    )
                    if existing_contact:
                        # if the existing contact is a full ReachableContact, adopt that
                        if all(
                            f in existing_contact for f in ["name", "phone", "email"]
                        ):
                            new_contact = ReachableContact(**existing_contact)
                        # otherwise, actually update the existing contact, as long as there are no conflicts
                        else:
                            conflicts = [
                                k
                                for k, v in existing_contact.items()
                                if v is not None and v != getattr(new_contact, k)
                            ]
                            if not len(conflicts):
                                cur.execute(
                                    """
                                    update reference.intermediary
                                    set contact = %(contact)s
                                    where intermediary_uid = %(intermediary_uid)s;
                                    """,
                                    {
                                        "intermediary_uid": existing_record[
                                            "intermediary_uid"
                                        ],
                                        "contact": self.contact.json(),
                                    },
                                )
                                # if there *are* conflicts, raise an error
                            else:
                                raise ValueError(
                                    f"contact given ({new_contact.json()}) "
                                    "conflicts with contact on file for that entity "
                                    f"(intermediary UID {existing_record['intermediary_uid']}, "
                                    f"contact {json.dumps(existing_contact)})\n"
                                    f"the following fields do not match: {json.dumps(conflicts)}"
                                )

                    # then check if a corresponding GA record already exists for the intermediary record
                    ga_record = cur.execute(
                        """
                        select * from reference.general_agency
                        where intermediary_uid = %(intermediary_uid)s;
                        """,
                        existing_record,
                    ).fetchone()
                    # if a GA record exists, return the existing record silently in test environments
                    # or fail in production; we do not want to return other GAs' UIDs
                    if ga_record:
                        if os.environ.get("PRODUCTION"):
                            raise ValueError(
                                f"general agency already exists: {self.json(indent=4)}"
                            )

                        self._uid = ga_record["ga_uid"]
                        self.name = existing_record["intermediary_name"]
                        self.address = address.Address(
                            **existing_record["intermediary_address"]
                        )
                        self.contact = new_contact
                        self.shortName = ga_record["short_name"]
                        return

                    # otherwise, add a GA record to go with the intermediary record
                    # and return the new record
                    # but check first that the shortname is unique
                    short_name_record = cur.execute(
                        """
                        select *
                        from reference.general_agency
                        where short_name = %(shortName)s;
                        """,
                        {"shortName": self.shortName},
                    ).fetchone()
                    if short_name_record:
                        raise ValueError(f"shortName '{self.shortName}' already in use")

                    self._uid = f"ga_{KsuidMs()}"
                    cur.execute(
                        """
                        insert into reference.general_agency (ga_uid, intermediary_uid, short_name)
                        values (%(uid)s, %(intermediary_uid)s, %(shortName)s);
                        """,
                        {
                            "uid": self.uid,
                            "intermediary_uid": existing_record["intermediary_uid"],
                            "shortName": self.shortName,
                        },
                    )
                    return

                # if no existing intermediary record, create that along with a corresponding GA record
                # and return the new record
                # but check first that the shortname is unique
                short_name_record = cur.execute(
                    """
                    select *
                    from reference.general_agency
                    where short_name = %(shortName)s;
                    """,
                    {"shortName": self.shortName},
                ).fetchone()
                if short_name_record:
                    raise ValueError(f"shortName '{self.shortName}' already in use")

                self._uid = f"ga_{KsuidMs()}"
                intermediary_uid = f"int_{KsuidMs()}"
                db_dict = {
                    "ga_uid": self.uid,
                    "intermediary_uid": intermediary_uid,
                    **dict(db.jsonize(self)),
                }
                cur.execute(
                    """
                    insert into reference.intermediary (
                          intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    )
                    values (
                          %(intermediary_uid)s
                        , %(name)s
                        , %(address)s
                        , %(contact)s
                    );
                    """,
                    db_dict,
                )
                cur.execute(
                    """
                    insert into reference.general_agency (
                          ga_uid
                        , intermediary_uid
                        , short_name
                    )
                    values (
                          %(ga_uid)s
                        , %(intermediary_uid)s
                        , %(shortName)s
                    );
                    """,
                    db_dict,
                )
        return

    @property
    def uid(self):
        return self._uid


class ResponseGeneralAgency(PavoBase):
    uid: str
    name: str
    address: address.Address
    contact: Optional[Contact]
    shortName: str

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)


class PolicyLevelFee(PavoBase):
    type: PolicyLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    class Config:
        schema_extra = {
            "example": {
                "type": "Policy Fee",
                "amount": 20,
            }
        }

    @validator("amount")
    def amount_is_zero_or_positive(cls, v, values):
        if v is None:
            return 0

        if v < 0:
            raise ValueError(
                f"Fee amount ({v} for {values['type']}) cannot be less than zero."
            )

        return v

    def __init__(self, **data):
        super().__init__(**data)
        # _financed is currently set via overall rules
        # rules could vary by provider in the future, but we do not expect this
        self._financed = self.type == PolicyLevelFeeType.TAX_STAMP_FEE
        return

    @property
    def financed(self):
        return self._financed


class PolicyLevelFeeQuote(PavoBase):
    type: PolicyLevelFeeType
    amount: decimal.Decimal
    financed: bool

    class Config:
        schema_extra = {
            "example": {"type": "Policy Fee", "amount": 20, "financed": False}
        }

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["financed"] = obj.financed
        return cls(d)


class ApplicationLevelFee(PavoBase):
    type: ApplicationLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    class Config:
        schema_extra = {"example": {"type": "Setup Fee", "amount": 0}}

    def amount_is_zero_or_positive(cls, v, values):
        if v is None:
            return 0

        if v < 0:
            raise ValueError(
                f"Fee amount ({v} for {values['type']}) cannot be less than zero."
            )

        return v

    def __init__(self, **data):
        super().__init__(**data)
        # _financed is currently set via overall rules
        # the rule is that application-level fees are not financed :)
        # rules could vary by provider in the future, but we do not expect this
        self._financed = False
        return

    @property
    def financed(self):
        return self._financed


class ApplicationLevelFeeQuote(PavoBase):
    type: ApplicationLevelFeeType
    amount: decimal.Decimal
    financed: bool

    class Config:
        schema_extra = {
            "example": {"type": "Setup Fee", "amount": 0, "financed": False}
        }

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["financed"] = obj.financed
        return cls(d)


class BasePolicy(PavoBase):
    # new policies are only created by POSTs to the /application endpoint
    # for NewPolicy, application_uid and has_ga are set there
    # for PatchPolicy, they're set via a database call
    carrierSameAsApplication: Optional[bool]
    # carrier is added in subclasses
    policyNumber: Optional[str] = "TBD"
    lob: Optional[str]
    intermediariesSameAsApplication: Optional[bool]
    # intermediaries are added in subclasses
    inceptionDate: Optional[date]
    expirationDate: Optional[date]
    policyTerm: Optional[int]  # usually 12, but required
    policyTermUnit: Optional[Literal["days", "months", "years"]] = "months"
    premium: Optional[decimal.Decimal]
    # fees are added in subclasses
    minimumEarnedPercent: Optional[decimal.Decimal]
    daysToCancel: Optional[int]
    hasShortRateTerms: Optional[bool]
    hasFilings: Optional[bool]
    customGuid: Optional[str]
    # TODO could do _defaults as a class attribute,
    # as long as it's not added to .json() and .dict()
    _defaults: Optional[dict] = PrivateAttr()
    _application_uid: Optional[str] = PrivateAttr()
    _has_ga: Optional[bool] = PrivateAttr()
    _lob_uid: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[list[str]] = PrivateAttr()

    def __init__(self, **data):
        # fields required for a verified quote, along with their defaults
        self._defaults = {
            "minimumEarnedPercent": 0,
            "daysToCancel": 10,
            "hasShortRateTerms": False,
            "hasFilings": False,
        }
        super().__init__(**data)
        for field in ["application_uid", "lob_uid", "has_ga"]:
            if field in data:
                setattr(self, f"_{field}", data[field])
            else:
                setattr(self, f"_{field}", None)
        if self.lob and not self.lob_uid:
            with db.pool.connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    properties = cur.execute(
                        "select * from reference.lob where lob_name = %(lob_name)s",
                        {"lob_name": self.lob},
                    ).fetchone()
                    if not properties:
                        raise ValueError(f"{self.lob} not in list of known LOBs")
                    self._lob_uid = properties.get("lob_uid")
        return

    @property
    def defaults(self):
        return self._defaults

    @property
    def application_uid(self):
        return self._application_uid

    @property
    def has_ga(self):
        return self._has_ga

    @property
    def lob_uid(self):
        return self._lob_uid

    @property
    def pleaseVerify(self):
        return self._pleaseVerify


class NewPolicy(BasePolicy):
    # new policies are only created by POSTs to the /application endpoint
    # application_uid and (if applicable) ga are set there
    # 5 fields from BasePolicy are required for new policies
    lob: str
    inceptionDate: date
    expirationDate: date
    policyTerm: int
    premium: decimal.Decimal
    # 3 fields added
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    fees: Optional[list[PolicyLevelFee]]
    _uid: Optional[str] = PrivateAttr()

    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)

        # any fields required for a verified quote,
        # default them and note that they're needed
        self._uid = f"pol_{KsuidMs()}"
        please_verify = []
        for k, v in self.defaults.items():
            if getattr(self, k) is None:
                please_verify.append(k)
                setattr(self, k, v)

        if self.carrierSameAsApplication:
            # if same as application, ignore on the policy level
            # also, we will check in NewApplication that it's set there
            self.carrier = None
        elif not self.carrier:
            raise ValueError(
                "carrier must be set at a policy level "
                "if not the same as the rest of the application"
            )

        if self.intermediariesSameAsApplication:
            # if same as application, ignore on the policy level
            self.intermediaries = None
        elif self.intermediaries:
            # check that there are not too many intermediaries
            max_intermediaries = 1 if self.has_ga else 2
            if len(self.intermediaries) > max_intermediaries:
                raise ValueError(
                    "policy cannot list more than 2 intermedaries, "
                    "or 1 if the agency connects to Pavo through a GA"
                )

            # add intermediaries to the database
            for intermediary in self.intermediaries:
                cur.execute(
                    """
                    insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
                    values (%(uid)s, %(intermediary_uid)s, %(placement)s);
                    """,
                    {
                        "uid": self.uid,
                        "intermediary_uid": intermediary.uid,
                        "placement": intermediary.placement,
                    },
                )

        self._pleaseVerify = please_verify if len(please_verify) else None
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # intermediaries are left for application __init__
                # application __init__ also checks that carrier is set somewhere, if left out here
                cur.execute(
                    """
                    insert into funnel.policy (
                          policy_uid
                        , application_uid
                        , carrier_same_as_application
                        , carrier_uid
                        , policy_number
                        , lob_uid
                        , intermediaries_same_as_application
                        , inception_date
                        , expiration_date
                        , policy_term
                        , policy_term_unit
                        , premium
                        , fees
                        , minimum_earned_percent
                        , days_to_cancel
                        , has_short_rate_terms
                        , has_filings
                        , custom_guid
                        , please_verify
                    )
                    values (
                          %(uid)s
                        , %(application_uid)s
                        , %(carrierSameAsApplication)s
                        , %(carrier_uid)s
                        , %(policyNumber)s
                        , %(lob_uid)s
                        , %(intermediariesSameAsApplication)s
                        , %(inceptionDate)s
                        , %(expirationDate)s
                        , %(policyTerm)s
                        , %(policyTermUnit)s
                        , %(premium)s
                        , %(fees)s
                        , %(minimumEarnedPercent)s
                        , %(daysToCancel)s
                        , %(hasShortRateTerms)s
                        , %(hasFilings)s
                        , %(customGuid)s
                        , %(pleaseVerify)s
                    );
                    """,
                    {
                        "uid": self.uid,
                        "application_uid": self.application_uid,
                        "carrier_uid": None if not self.carrier else self.carrier.uid,
                        "lob_uid": self.lob_uid,
                        "pleaseVerify": None
                        if not self.pleaseVerify
                        else json.dumps(self.pleaseVerify),
                        **dict(db.jsonize(self)),
                    },
                )

    @property
    def uid(self):
        return self._uid


class PatchPolicy(BasePolicy):
    uid: str
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    fees: Optional[list[PolicyLevelFee]]

    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)
        skip_db = ["uid", "carrier", "intermediaries", "lob", "fees"]
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    # TODO test; SQL dialects can be squirrely about aliases and asterisks
                    """
                    select p.*
                        , (app.carrier_uid is not null) as application_has_carrier
                        , (ag.ga_uid is not null) as has_ga
                        , l.lob_name
                    from funnel.policy p
                        left join reference.lob l
                            on p.lob_uid = l.lob_uid
                        left join funnel.application app
                            on p.application_uid = app.application_uid
                        left join reference.agency ag
                            on app.agency_uid = ag.agency_uid
                    where policy_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"policy '{self.uid}' does not exist")

                # update any fields included
                # TODO currently handled as several UPDATE statements;
                # might one dynamic query be almost as easy, making all the updates at once?
                # would it be more performant?
                self._application_uid = existing_record["application_uid"]
                self._has_ga = existing_record["has_ga"]
                # NOTE I don't entirely understand how
                # but existing_record["please_verify"] is already a list, not a JSON string
                self._pleaseVerify = existing_record["please_verify"]
                something_new_verified = False
                # if carrier is same as application, leave it at the application level
                # only even check the carrier if carrierSameAsApplication is false or omitted
                if self.carrierSameAsApplication:
                    # carrier must be set at the application level
                    # NOTE no need to check existing_record["carrier_same_as_application"]
                    # b/c if that is true, we'd have already checked when it was set
                    if not existing_record["application_has_carrier"]:
                        raise ValueError(
                            "policy carrier is said to be same as application level, "
                            "but carrier is not set at the application level"
                        )

                    # if the carrier *is* set at the application level,
                    # remove it at the policy level
                    self.carrier = None
                    cur.execute(
                        """
                        update funnel.policy
                        set carrier_same_as_application = true
                            , carrier_uid = null
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    )
                elif self.carrier:
                    # if user is updating the carrier, change it in the DB
                    cur.execute(
                        """
                        update funnel.policy
                        set carrier_uid = %(carrier_uid)s
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "carrier_uid": self.carrier.uid},
                    )
                elif existing_record["carrier_uid"]:
                    # if there was a carrier set before, set it here as well
                    self.carrier = RequestCarrier(uid=existing_record["carrier_uid"])
                # with intermediaries, if it's "same as application" but the application doesn't have any,
                # that's actually fine
                if self.intermediariesSameAsApplication:
                    # intermediaries are ignored when same as application
                    self.intermediaries = None
                    # NOTE deleting leaves holes in the numbering, and I'm AOK with that
                    cur.execute(
                        """
                        -- update policy table
                        update funnel.policy
                        set intermediaries_same_as_application = true
                        where policy_uid = %(uid)s;
                        -- update policy-intermediary table
                        delete from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    )
                elif self.intermediaries:
                    max_intermediaries = 1 if self.has_ga else 2
                    if len(self.intermediaries) > max_intermediaries:
                        raise ValueError(
                            "policy cannot list more than 2 intermedaries, "
                            "or 1 if the agency connects to Pavo through a GA"
                        )

                    # NOTE that deleting and re-inserting leaves holes in the numbering, and I'm AOK with that
                    cur.execute(
                        """
                        delete from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "intermediary_uid": self.intermediary.uid},
                    )
                    for intermediary in self.intermediaries:
                        cur.execute(
                            """
                            insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
                            values (%(uid)s, %(intermediary_uid)s, %(placement)s);
                            """,
                            {
                                "uid": self.uid,
                                "intermediary_uid": intermediary.uid,
                                "placement": intermediary.placement,
                            },
                        )
                else:
                    existing_intermediaries = cur.execute(
                        """
                        select * from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    ).fetchall()
                    if len(existing_intermediaries) and not self.intermediaries:
                        self.intermediaries = [
                            RequestIntermediary(
                                uid=intermediary["intermediary_uid"],
                                placement=intermediary["placement"],
                            )
                            for intermediary in existing_intermediaries
                        ]
                if self.lob_uid:
                    cur.execute(
                        """
                        update funnel.policy
                        set lob_uid = %(lob_uid)s
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "lob_uid": self.lob_uid},
                    )
                else:
                    self.lob = existing_record["lob_name"]
                    self._lob_uid = existing_record["lob_uid"]
                # TODO how does a caller say "oh I didn't mean to add fees; let me use a PATCH to set them to None"?
                # this question may go for other fields as well
                # there's also no way to unset one of the "defaulted" fields, and add it back to "pleaseVerify"
                # but I'm not aprticularly worried about that one at the moment.
                if self.fees:
                    cur.execute(
                        """
                        update funnel.policy
                        set fees = %(fees)s
                        where policy_uid = %(uid)s;
                        """,
                        {
                            "uid": self.uid,
                            "fees": "["
                            + ",".join([fee.json() for fee in self.fees])
                            + "]",
                        },
                    )
                elif existing_record["fees"]:
                    self.fees = [
                        # NOTE again surprised that it's already a list
                        # and not a JSON dump of a list
                        PolicyLevelFee(**fee)
                        for fee in existing_record["fees"]
                    ]
                for f in self.__fields__.keys():
                    if f in skip_db:
                        # skip it: irrelevant, or already set above
                        continue
                    v = getattr(self, f)
                    field = db.camel_to_snake(f)
                    if v is None:
                        # was not set in this patch; add it to the object and move on
                        setattr(self, f, existing_record[field])
                        continue
                    if f in self.defaults:
                        # was set in this patch and now no longer needs verification
                        self._pleaseVerify.remove(f)
                        something_new_verified = True
                    # was set in this patch; add it to the database
                    cur.execute(
                        sql.SQL(
                            """
                            update funnel.policy
                            set {field} = %(value)s
                            where policy_uid = %(uid)s;
                            """
                        ).format(field=sql.Identifier(field)),
                        {"uid": self.uid, "value": v},
                    )
                if something_new_verified:
                    if not len(self.pleaseVerify):
                        self._pleaseVerify = None
                    cur.execute(
                        """
                        update funnel.policy
                        set please_verify = %(pleaseVerify)s
                        where policy_uid = %(uid)s;
                        """,
                        {
                            "uid": self.uid,
                            "pleaseVerify": None
                            if not self.pleaseVerify
                            else json.dumps(self.pleaseVerify),
                        },
                    )
                    application_please_verify = (
                        cur.execute(
                            """
                            select please_verify
                            from funnel.application
                            where application_uid = %(application_uid)s;
                            """,
                            {"application_uid": self.application_uid},
                        ).fetchone()["please_verify"]
                        or {}
                    )
                    if not self.pleaseVerify:
                        application_please_verify.pop(f"/policy/{self.uid}", None)
                    else:
                        application_please_verify[
                            f"/policy/{self.uid}"
                        ] = self._pleaseVerify
                    cur.execute(
                        """
                        update funnel.application
                        set please_verify = %(application_please_verify)s
                        where application_uid = %(application_uid)s;
                        """,
                        {
                            "application_uid": self.application_uid,
                            "application_please_verify": None
                            if not len(application_please_verify)
                            else json.dumps(application_please_verify),
                        },
                    )
        return


class ResponsePolicy(BasePolicy):
    uid: str
    carrier: Optional[ResponseCarrier]
    intermediaries: Optional[list[ResponseIntermediary]]
    fees: Optional[list[PolicyLevelFee]]

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        d["application_uid"] = obj.application_uid
        d["lob_uid"] = obj.lob_uid
        d["pleaseVerify"] = obj.pleaseVerify
        # TODO are these next 2 sections necessary?
        # or does it automatically coerce it into the riight classes
        if obj.carrier:
            d["carrier"] = ResponseCarrier(**obj.carrier.dict())
        if obj.intermediaries:
            d["intermediaries"] = [
                ResponseIntermediary(**intermediary.dict())
                for intermediary in obj.intermediaries
            ]
        return cls(**d)


# NOTE application classes might be refactored in the future
# to include a BaseApplication superclass
# but currently most if not all fields vary slightly from one class to the next
class NewApplication(PavoBase):
    partner: Optional[str]  # we may have some free-floating agencies later
    agency: str
    type: Literal["Commercial", "Personal"]
    insured: RequestInsured
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    policies: list[NewPolicy]
    _uid: Optional[str] = PrivateAttr()
    _partner_uid: Optional[str] = PrivateAttr()
    _ga: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[dict] = PrivateAttr()

    def __init__(self, **data):
        # assign a UID
        self._uid = f"app_{KsuidMs()}"
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check that the agency platform partner listed is actually in the database, and grab the UID
                if data.get("partner", None):
                    partner_record = cur.execute(
                        """
                        select partner_uid
                        from reference.partner
                        where partner_name = %(partner)s
                            or short_name = %(partner)s;
                        """,
                        {"partner": data["partner"]},
                    ).fetchone()
                    if not partner_record:
                        raise ValueError(f"unknown partner '{data['partner']}'")

                    self._partner_uid = partner_record["partner_uid"]
                # check that the agency listed is actually in the database,
                # and note if they have a general agency
                agency_record = cur.execute(
                    """
                    select agency_uid, ga_uid
                    from reference.agency
                    where agency_uid = %(agency)s;
                    """,
                    {"agency": data["agency"]},
                ).fetchone()
                if not agency_record:
                    raise ValueError(f"agency '{data['agency']}' does not exist")

                self._ga = agency_record["ga_uid"]
                # add the application UID and GA info for each policy (used in NewPolicy.__init__)
                for p in data["policies"]:
                    p["application_uid"] = self.uid
                    p["has_ga"] = self.ga is not None
                # create record so that when policies are added it doesn't throw an error
                cur.execute(
                    """
                    insert into funnel.application (
                          application_uid
                        , application_type
                        , partner_uid
                        , agency_uid
                    )
                    values (
                          %(uid)s
                        , %(type)s
                        , %(partner_uid)s
                        , %(agency)s
                    );
                    """,
                    {
                        "uid": self.uid,
                        "type": data["type"],
                        "partner_uid": self.partner_uid,
                        "agency": data["agency"],
                    },
                )
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                if not self.carrier:
                    if any(p.carrierSameAsApplication for p in self.policies):
                        # oops! carrier is not specified for one or more policies.
                        # roll back all records (postgres cascade delete)
                        # and make the caller re-submit the application.
                        cur.execute(
                            """
                            delete from funnel.application
                            where application_uid = %(uid)s;
                            """,
                            {"uid": self.uid},
                        )
                        raise ValueError(
                            "if carrier is not specified at the application level, "
                            "it must be specified for each policy. "
                            "please resubmit."
                        )
                self._pleaseVerify = dict(
                    (f"/policy/{policy.uid}", policy.pleaseVerify)
                    for policy in self.policies
                )
                cur.execute(
                    """
                    update funnel.application
                    set insured_uid = %(insured_uid)s
                        , carrier_uid = %(carrier_uid)s
                        , please_verify = %(pleaseVerify)s
                    where application_uid = %(uid)s;
                    """,
                    {
                        "uid": self.uid,
                        "insured_uid": self.insured.uid,
                        "carrier_uid": None if not self.carrier else self.carrier.uid,
                        "pleaseVerify": json.dumps(self.pleaseVerify),
                    },
                )

    @property
    def uid(self):
        return self._uid

    @property
    def partner_uid(self):
        return self._partner_uid

    @property
    def ga(self):
        return self._ga

    @property
    def pleaseVerify(self):
        return self._pleaseVerify


class PatchApplication(PavoBase):
    uid: str
    # disallowing changes to the partner and agency for now
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    policies: Optional[list[NewPolicy]]
    abandoned: Optional[bool]
    _agency: Optional[str] = PrivateAttr()
    _type: Optional[str] = PrivateAttr()
    _insured: Optional[RequestInsured] = PrivateAttr()
    _partner: Optional[str] = PrivateAttr()
    _partner_uid: Optional[str] = PrivateAttr()
    _ga: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[dict] = PrivateAttr()

    def __init__(self, **data):
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    """
                    select app.*
                        , ag.agency_uid
                        , p.partner_name
                    from funnel.application app
                        left join reference.agency ag
                            on app.agency_uid = ag.agency_uid
                        left join reference.partner p
                            on app.partner_uid = p.partner_uid
                    where app.application_uid = %(uid)s;
                    """,
                    {"uid": data["uid"]},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"application '{self.uid}' does not exist")

                self._ga = existing_record["agency_uid"]
                self._partner = existing_record["partner_name"]
                self._partner_uid = existing_record["partner_uid"]
                self._pleaseVerify = existing_record["please_verify"]
                self._agency = existing_record["agency_uid"]
                self._type = existing_record["application_type"]
                self._insured = RequestInsured(uid=existing_record["insured_uid"])
                if "insured" in data:
                    raise ValueError(
                        "to update insured data for this application, "
                        f"send a PATCH request to /insured/{existing_record['insured_uid']}"
                    )

                if "policies" in data:
                    if any(p.get("uid", None) for p in data["policies"]):
                        raise ValueError(
                            "one or more policies includes a UID. "
                            "to update details for an existing policy, "
                            "send a PATCH request to /policy/{uid}"
                        )

                    for p in data["policies"]:
                        p["application_uid"] = self.uid
                        p["has_ga"] = self.ga is not None
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # NOTE any new policies are added to the database in super().__init__(**data)
                # NOTE if they're trying to change details on a carrier or intermediary,
                # just ignore them; I'm not even bothering to send an error there.
                # they can of course change *which* carrier or intermediary they use.
                if self.carrier:
                    # NOTE not making a way to remove a carrier from the application altogether
                    if self.carrier.uid != existing_record["carrier_uid"]:
                        cur.execute(
                            """
                            update funnel.application
                            set carrier_uid = %(carrier_uid)s
                            where application_uid = %(uid)s;
                            """,
                            {"carrier_uid": self.carrier.uid, "uid": self.uid},
                        )
                if self.intermediaries:
                    if not len(self.intermediaries):
                        cur.execute(
                            """
                            delete from funnel.application_intermediary
                            where application_uid = %(uid)s;
                            """,
                            {"uid": self.uid},
                        )

                    if any(p.carrierSameAsApplication for p in self.policies):
                        # oops! carrier is not specified for one or more policies.
                        # roll back all records (postgres cascade delete)
                        # and make the caller re-submit the application.
                        cur.execute(
                            """
                            delete from funnel.application
                            where application_uid = %(uid)s;
                            """,
                            {"uid": self.uid},
                        )
                        raise ValueError(
                            "if carrier is not specified at the application level, "
                            "it must be specified for each policy. "
                            "please resubmit."
                        )
                # TODO need to add policies in here.
                # this is critical, but really want to wait to do this until refactoring.
                # see very temporary workaround in ResponseApplication.create_response()

    @property
    def partner(self):
        return self._partner

    @property
    def partner_uid(self):
        return self._partner_uid

    @property
    def ga(self):
        return self._ga

    @property
    def pleaseVerify(self):
        return self._pleaseVerify

    @property
    def agency(self):
        return self._agency

    @property
    def type(self):
        return self._type

    @property
    def insured(self):
        return self._insured


class ResponseApplication(PavoBase):
    uid: str
    partner: Optional[str]
    agency: str
    type: Literal["Commercial", "Personal"]
    insured: ResponseInsured
    carrier: Optional[ResponseCarrier]
    intermediaries: Optional[list[ResponseIntermediary]]
    policies: list[ResponsePolicy]
    abandoned: Optional[bool]
    verified: bool
    pleaseVerify: Optional[dict]
    # TODO asdf add quotes!

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        d["partner"] = obj.partner
        d["partner_uid"] = obj.partner_uid
        d["ga"] = obj.ga
        d["verified"] = not any(len(v) for v in (obj.pleaseVerify or {}).values())
        d["pleaseVerify"] = obj.pleaseVerify
        d["agency"] = obj.agency
        d["type"] = obj.type
        d["insured"] = obj.insured
        # TODO do we want to keep these carrier and intermediary blocks?
        # are they needed?
        if obj.carrier:
            d["carrier"] = ResponseCarrier(**obj.carrier.dict())
        if obj.intermediaries:
            d["intermediaries"] = [
                ResponseIntermediary(**intermediary.dict())
                for intermediary in obj.intermediaries
            ]
        d["policies"] = [
            # TODO the "or" should not be possible here!
            # fix this as we refactor
            ResponsePolicy.create_response(policy)
            for policy in (obj.policies or [])
        ]
        response = cls(**d)
        return response


def validate_intermediary_numbering(intermediaries: Optional[list] = None) -> list:
    if intermediaries is None:
        return []
    placements = sorted([intermediary.placement for intermediary in intermediaries])
    if placements == list(range(1, placements[-1] + 1)):
        return intermediaries
    else:
        raise ValueError(
            "multiple intermediaries should be numbered sequentially from 1"
        )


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


# TODO currently phone validation is US-only
# US area codes cannot start with 0 or 1 (https://en.wikipedia.org/wiki/Category:Area_codes_in_the_United_States)
# this takes any format at all: parens, dashes, periods, spaces.
# it only has to have 10 digits grouped as 3-3-4.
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
