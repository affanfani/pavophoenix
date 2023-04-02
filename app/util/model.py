import decimal, re
from copy import deepcopy
from psycopg import Cursor
from psycopg.rows import dict_row
from pydantic import EmailStr, validator, PrivateAttr
from typing import Optional, Literal, Union
from enum import Enum
from datetime import date
from . import address, db
from .io import PavoBase
from ksuid import KsuidMs

# TODO consider FastAPI "response model": https://fastapi.tiangolo.com/tutorial/response-model/
# see https://stackoverflow.com/a/65907609 for inspiration on subclass structure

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

    # TODO verify: not entirely sure I need to specify these twice
    @validator("phone")
    def check_phone(cls, v):
        return validate_phone(v)

    @validator("email")
    def check_email(cls, v):
        return v.lower()


class Insured(PavoBase):
    # NOTE add uid post-MVP; refactor into subclasses
    # for now treat all insureds as new, and don't even give them their own DB table
    name: str
    dba: Optional[str]
    addresses: address.InsuredAddresses
    contact: ReachableContact


class KnownAgency(PavoBase):
    # NOTE for MVP, all calls will require agency IDs (KnownAgencies)
    # and all details will be called up from the DB
    uid: str
    _name: str = PrivateAttr()
    _addresses: address.EntityAddresses = PrivateAttr()
    _contact: ReachableContact = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                properties = cur.execute(
                    "select * from reference.agency where agency_uid = %(agency_uid)s",
                    {"agency_uid": self.uid},
                ).fetchone()
                self._name = properties.get("agency_name")
                self._addresses = address.EntityAddresses(**properties.get("addresses"))
                self._contact = ReachableContact(**properties.get("contact"))

    @property
    def name(self):
        return self._name

    @property
    def addresses(self):
        return self._addresses

    @property
    def contact(self):
        return self._contact


class ResponseAgency(PavoBase):
    uid: str
    name: str
    addresses: address.ResponseEntityAddresses
    contact: ReachableContact

    @classmethod
    def create_response(cls, obj):
        # NOTE here and elsewhere, we don't simply use cls(**dict(obj))
        # because dict() doesn't capture private attributes
        return cls(
            uid=obj.uid,
            name=obj.name,
            addresses=address.ResponseEntityAddresses.create_response(obj.addresses),
            contact=obj.contact,
        )


class KnownCarrier(PavoBase):
    # NOTE for MVP, all calls will require entity IDs (KnownEntities)
    # and all details will be called up from the DB
    uid: str
    _name: str = PrivateAttr()
    _address: address.KnownAddress = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                properties = cur.execute(
                    "select * from reference.carrier where carrier_uid = %(carrier_uid)s",
                    {"carrier_uid": self.uid},
                ).fetchone()
                self._name = properties.get("carrier_name")
                self._address = address.KnownAddress(
                    **properties.get("carrier_address")
                )

    @property
    def name(self):
        return self._name

    @property
    def address(self):
        return self._address


class ResponseCarrier(PavoBase):
    uid: str
    name: str
    address: address.Address

    @classmethod
    def create_response(cls, obj):
        return cls(
            uid=obj.uid,
            name=obj.name,
            address=address.Address(**dict(obj.address)),
        )


class KnownIntermediary(PavoBase):
    """Intermediaries are any entities that stand between the carrier and the retail agent:
    MGA, wholesaler, non-retail broker, etc."""

    # NOTE: for MVP, all calls will require entity IDs (KnownIntermediaries)
    # and all details will be called up from the DB
    uid: str
    placement: Optional[int] = 1  # numbering starts from the agent
    _name: str = PrivateAttr()
    _address: address.KnownAddress = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                properties = cur.execute(
                    "select * from reference.intermediary where intermediary_uid = %(intermediary_uid)s",
                    {"intermediary_uid": self.uid},
                ).fetchone()
                self._name = properties.get("intermediary_name")
                self._address = address.KnownAddress(
                    **properties.get("intermediary_address")
                )

    @property
    def name(self):
        return self._name

    @property
    def address(self):
        return self._address


class ResponseIntermediary(PavoBase):
    uid: str
    placement: int
    name: str
    address: address.Address

    @classmethod
    def create_response(cls, obj):
        return cls(
            uid=obj.uid,
            placement=obj.placement,
            name=obj.name,
            address=address.Address(**dict(obj.address)),
        )


class PolicyLevelFee(PavoBase):
    type: PolicyLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    @validator("amount")
    def amount_is_zero(cls, v):
        if v is None:
            return decimal.Decimal(0)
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


class ApplicationLevelFee(PavoBase):
    type: ApplicationLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    @validator("amount")
    def amount_is_zero(cls, v):
        if v is None:
            return decimal.Decimal(0)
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


class NewPolicy(PavoBase):
    carrierSameAsApplication: bool
    carrier: Optional[KnownCarrier]
    policyNumber: Optional[str] = "TBD"
    lob: str
    intermediariesSameAsApplication: bool
    intermediaries: Optional[list[KnownIntermediary]] = []
    inceptionDate: date
    expirationDate: date
    policyTermMonths: int  # TODO any validation of inceptionDate, expirationDate, and policyTermMonths?
    premium: decimal.Decimal
    minimumEarnedPercent: Optional[decimal.Decimal]
    fees: Optional[list[PolicyLevelFee]] = []
    hasShortRateTerms: bool
    hasFilings: bool
    externalGUID: Optional[str]
    _uid: Optional[str] = PrivateAttr()  # NOTE set in Application init
    _lob_uid: Optional[str] = PrivateAttr()

    # TODO verify: do validators need to be repeated in subclasses?
    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                properties = cur.execute(
                    "select * from reference.lob where lob_name = %(lob_name)s",
                    {"lob_name": self.lob},
                ).fetchone()
                if not properties:
                    raise ValueError(f"{self.lob} not in list of known LOBs")
                self._lob_uid = properties.get("lob_uid")

    @property
    def uid(self):
        return self._uid

    @property
    def lob_uid(self):
        return self._lob_uid


class KnownPolicy(PavoBase):
    # we prefer users use either their own external GUID for policies
    # or our UID, returned when the application is created
    # this helps us Pavo and our providers track the same policies across any application updates
    # this becomes particularly important when there are multiple policies of the same LOB from the same carrier
    # TODO we do not check intermediaries, if we ever wanted to add that to the matching logic

    # NOTE even though this is identical to NewPolicy except for uid,
    # we do not make it a subclass of NewPolicy, or pydantic throws a NameError:
    # Field name "uid" shadows a BaseModel attribute; use a different field name with "alias='uid'".
    uid: Optional[str]
    carrierSameAsApplication: bool
    carrier: Optional[KnownCarrier]
    policyNumber: Optional[str] = "TBD"
    lob: str
    intermediariesSameAsApplication: bool
    intermediaries: Optional[list[KnownIntermediary]] = []
    inceptionDate: date
    expirationDate: date
    policyTermMonths: int
    premium: decimal.Decimal
    minimumEarnedPercent: Optional[decimal.Decimal]
    fees: Optional[list[PolicyLevelFee]] = []
    hasShortRateTerms: bool
    hasFilings: bool
    externalGUID: Optional[str]
    _lob_uid: Optional[str] = PrivateAttr()

    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                properties = cur.execute(
                    "select * from reference.lob where lob_name = %(lob_name)s",
                    {"lob_name": self.lob},
                ).fetchone()
                if not properties:
                    raise ValueError(f"{self.lob} not in list of known LOBs")
                self._lob_uid = properties.get("lob_uid")

    @property
    def lob_uid(self):
        return self._lob_uid


class ResponsePolicy(PavoBase):
    uid: str
    carrier: ResponseCarrier
    policyNumber: str
    lob: str
    intermediaries: list[ResponseIntermediary]
    inceptionDate: date
    expirationDate: date
    policyTermMonths: int
    premium: decimal.Decimal
    minimumEarnedPercent: Optional[decimal.Decimal]
    fees: Optional[list[PolicyLevelFee]] = []
    hasShortRateTerms: bool
    hasFilings: bool
    externalGUID: Optional[str]

    @classmethod
    def create_response(cls, obj):
        return cls(
            uid=obj.uid,
            carrier=ResponseCarrier.create_response(obj.carrier),
            policyNumber=obj.policyNumber,
            lob=obj.lob,
            intermediaries=[
                ResponseIntermediary.create_response(x) for x in obj.intermediaries
            ],
            inceptionDate=obj.inceptionDate,
            expirationDate=obj.expirationDate,
            policyTermMonths=obj.policyTermMonths,
            premium=obj.premium,
            minimumEarnedPercent=obj.minimumEarnedPercent,
            fees=obj.fees,
            hasShortRateTerms=obj.hasShortRateTerms,
            hasFilings=obj.hasFilings,
            externalGUID=obj.externalGUID,
        )


class NewApplication(PavoBase):
    _uid: str = PrivateAttr()
    insured: Insured
    type: Literal["Commercial", "Personal"]
    agency: KnownAgency
    carrier: KnownCarrier
    intermediaries: Optional[list[KnownIntermediary]] = []
    policies: list[NewPolicy]
    fees: Optional[list[ApplicationLevelFee]] = []

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v)

    def __init__(self, **data):
        super().__init__(**data)
        # validate carriers and intermediaries for all policies before writing to DB
        for policy in self.policies:
            if not policy.carrierSameAsApplication and policy.carrier is None:
                raise ValueError(
                    "carrier must be specified if not the same as the rest of the application"
                )
            elif policy.carrierSameAsApplication:
                policy.carrier = deepcopy(self.carrier)
            # NOTE: if carrier is same as application and carrier is also specified for the policy, policy-level carrier is written over
            if not policy.intermediariesSameAsApplication and (
                policy.intermediaries is None or policy.intermediaries == []
            ):
                raise ValueError(
                    "intermediaries must be specified if not the same as the rest of the application"
                )
            elif policy.intermediariesSameAsApplication:
                policy.intermediaries = deepcopy(self.intermediaries)
            # NOTE: if intermediaries are same as application and intermediaries are also specified for the policy, policy-level intermediaries are written over

        self._uid = f"app_{KsuidMs()}"
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                insert_application(
                    application_uid=self._uid,
                    application_type=self.type,
                    agency_uid=self.agency.uid,
                    insured=self.insured,
                    fees=self.fees,
                    cursor=cur,
                )
                for policy in self.policies:
                    policy._uid = f"pol_{KsuidMs()}"
                    insert_policy(
                        policy_uid=policy.uid,
                        application_uid=self.uid,
                        carrier_uid=policy.carrier.uid,
                        policy_number=policy.policyNumber,
                        lob_uid=policy.lob_uid,
                        inception_date=policy.inceptionDate,
                        expiration_date=policy.expirationDate,
                        policy_term=policy.policyTermMonths,
                        premium=policy.premium,
                        fees=policy.fees,
                        minimum_earned_percent=policy.minimumEarnedPercent,
                        has_short_rate_terms=policy.hasShortRateTerms,
                        has_filings=policy.hasFilings,
                        cursor=cur,
                    )
                    for intermediary in policy.intermediaries:
                        insert_intermediary(
                            policy_uid=policy.uid,
                            intermediary_uid=intermediary.uid,
                            placement=intermediary.placement,
                            cursor=cur,
                        )

            conn.commit()
        return

    @property
    def uid(self):
        return self._uid


class KnownApplication(PavoBase):
    uid: str
    insured: Insured
    type: Literal["Commercial", "Personal"]
    agency: KnownAgency
    carrier: KnownCarrier
    intermediaries: Optional[list[KnownIntermediary]] = []
    policies: list[Union[KnownPolicy, NewPolicy]]
    fees: Optional[list[ApplicationLevelFee]] = []

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v)

    def __init__(self, **data):
        super().__init__(**data)
        # validate carriers and intermediaries for all policies before potentially writing to DB
        for policy in self.policies:
            if not policy.carrierSameAsApplication and policy.carrier is None:
                raise ValueError(
                    "carrier must be specified if not the same as the rest of the application"
                )
            elif policy.carrierSameAsApplication:
                policy.carrier = deepcopy(self.carrier)
            # NOTE: if carrier is same as application and carrier is also specified for the policy, policy-level carrier is written over
            if not policy.intermediariesSameAsApplication and (
                policy.intermediaries is None or policy.intermediaries == []
            ):
                raise ValueError(
                    "intermediaries must be specified if not the same as the rest of the application"
                )
            elif policy.intermediariesSameAsApplication:
                policy.intermediaries = deepcopy(self.intermediaries)
            # NOTE: if intermediaries are same as application and intermediaries are also specified for the policy, policy-level intermediaries are written over

        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                update_application(
                    application_uid=self.uid,
                    application_type=self.type,
                    agency_uid=self.agency.uid,
                    insured=self.insured,
                    fees=self.fees,
                    cursor=cur,
                )
                for policy in self.policies:
                    new_policy = False
                    if policy.uid:
                        policy_uid = policy.uid
                    elif policy.externalGUID:
                        policy_row = cur.execute(
                            """
                            select * from funnel.policy
                            where application_uid = %(application_uid)s and external_guid = %(external_guid)s;
                            """,
                            {
                                "application_uid": self.uid,
                                "external_guid": policy.externalGUID,
                            },
                        ).fetchone()  # TODO only takes first result, could be a problem if ever not unique per application
                        if policy_row:
                            policy_uid = policy_row["policy_uid"]
                            if isinstance(policy, KnownPolicy):
                                policy.uid = policy_uid
                            else:
                                policy._uid = policy_uid
                        else:
                            raise ValueError(
                                "external GUID not in DB"
                            )  # TODO this could be more graceful
                    else:
                        policy_rows = cur.execute(
                            """
                            select * from funnel.policy
                            where application_uid = %(application_uid)s
                                and carrier_uid = %(carrier_uid)s
                                and lob_uid = %(lob_uid)s;
                            """,
                            {
                                "application_uid": self.uid,
                                "carrier_uid": policy.carrier.uid,
                                "lob_uid": policy.lob_uid,
                            },
                        ).fetchall()
                        if (not policy_rows) or (len(policy_rows) > 1):
                            new_policy = True  # not dealing with multiple matches right now; just declaring it a new policy
                        else:
                            policy_uid = policy_rows[1]["policy_uid"]
                            if isinstance(policy, KnownPolicy):
                                policy.uid = policy_uid
                            else:
                                policy._uid = policy_uid
                    if new_policy:
                        policy_uid = f"pol_{KsuidMs()}"
                        insert_policy(
                            policy_uid=policy_uid,
                            application_uid=self._uid,
                            carrier_uid=policy.carrier.uid,
                            policy_number=policy.policyNumber,
                            lob_uid=policy.lob_uid,
                            inception_date=policy.inceptionDate,
                            expiration_date=policy.expirationDate,
                            policy_term=policy.policyTermMonths,
                            premium=policy.premium,
                            fees=policy.fees,
                            minimum_earned_percent=policy.minimumEarnedPercent,
                            has_short_rate_terms=policy.hasShortRateTerms,
                            has_filings=policy.hasFilings,
                            cursor=cur,
                        )
                        for intermediary in policy.intermediaries:
                            insert_intermediary(
                                policy_uid=policy_uid,
                                intermediary_uid=intermediary.uid,
                                placement=intermediary.placement,
                                cursor=cur,
                            )
                    else:
                        update_policy(
                            policy_uid=policy_uid,
                            application_uid=self.uid,
                            carrier_uid=policy.carrier.uid,
                            policy_number=policy.policyNumber,
                            lob_uid=policy.lob_uid,
                            inception_date=policy.inceptionDate,
                            expiration_date=policy.expirationDate,
                            policy_term=policy.policyTermMonths,
                            premium=policy.premium,
                            fees=policy.fees,
                            minimum_earned_percent=policy.minimumEarnedPercent,
                            has_short_rate_terms=policy.hasShortRateTerms,
                            has_filings=policy.hasFilings,
                            cursor=cur,
                        )
                        cur.execute(
                            # not overthinking this for now; deleting and replacing records
                            # yes this makes holes in serial primary key numbering
                            """
                            delete from funnel.policy_intermediary
                            where policy_uid = %(policy_uid)s;
                            """,
                            {"policy_uid": policy_uid},
                        )
                        for intermediary in policy.intermediaries:
                            insert_intermediary(
                                policy_uid=policy_uid,
                                intermediary_uid=intermediary.uid,
                                placement=intermediary.placement,
                                cursor=cur,
                            )

            conn.commit()
        return


class ResponseApplication(PavoBase):
    # TODO consider: currently returning carrier and intermediaries only at policy level
    # is that poor form? changing the output format from the input format like that?
    uid: str
    insured: Insured
    type: str
    agency: ResponseAgency
    policies: list[ResponsePolicy]
    fees: Optional[list[ApplicationLevelFee]] = []

    @classmethod
    def create_response(cls, obj):
        return cls(
            uid=obj.uid,
            insured=obj.insured,
            type=obj.type,
            agency=ResponseAgency.create_response(obj.agency),
            policies=[ResponsePolicy.create_response(x) for x in obj.policies],
            fees=obj.fees,
        )


def insert_application(
    application_uid: str,
    application_type: str,
    agency_uid: str,
    insured: Insured,
    fees: list,
    cursor: Cursor,
):
    cursor.execute(
        """
        insert into funnel.application (
              application_uid
            , application_type
            , agency_uid
            , insured
            , fees
        )
        values (
              %(application_uid)s
            , %(application_type)s
            , %(agency_uid)s
            , %(insured)s
            , %(fees)s
        );
        """,
        {
            "application_uid": application_uid,
            "application_type": application_type,
            "agency_uid": agency_uid,
            "insured": insured.json(),
            "fees": "[" + ",".join([fee.json() for fee in fees]) + "]",
        },
    )


def insert_policy(
    policy_uid: str,
    application_uid: str,
    carrier_uid: str,
    policy_number: str,
    lob_uid: str,
    inception_date: date,
    expiration_date: date,
    policy_term: int,
    premium: decimal.Decimal,
    fees: list,
    minimum_earned_percent: decimal.Decimal,
    has_short_rate_terms: bool,
    has_filings: bool,
    cursor: Cursor,
) -> None:
    cursor.execute(
        """
        insert into funnel.policy (
              policy_uid
            , application_uid
            , carrier_uid
            , policy_number
            , lob_uid
            , inception_date
            , expiration_date
            , policy_term
            , premium
            , fees
            , minimum_earned_percent
            , has_short_rate_terms
            , has_filings
        )
        values (
              %(policy_uid)s
            , %(application_uid)s
            , %(carrier_uid)s
            , %(policy_number)s
            , %(lob_uid)s
            , %(inception_date)s
            , %(expiration_date)s
            , %(policy_term)s
            , %(premium)s
            , %(fees)s
            , %(minimum_earned_percent)s
            , %(has_short_rate_terms)s
            , %(has_filings)s
        );
        """,
        {
            "policy_uid": policy_uid,
            "application_uid": application_uid,
            "carrier_uid": carrier_uid,
            "policy_number": policy_number,
            "lob_uid": lob_uid,
            "inception_date": inception_date,
            "expiration_date": expiration_date,
            "policy_term": policy_term,
            "premium": premium,
            "fees": "[" + ",".join([fee.json() for fee in fees]) + "]",
            "minimum_earned_percent": minimum_earned_percent,
            "has_short_rate_terms": has_short_rate_terms,
            "has_filings": has_filings,
        },
    )


def insert_intermediary(
    policy_uid: str, intermediary_uid: str, placement: str, cursor: Cursor
) -> None:
    cursor.execute(
        """
        insert into funnel.policy_intermediary (
              policy_uid
            , intermediary_uid
            , placement
        )
        values (
              %(policy_uid)s
            , %(intermediary_uid)s
            , %(placement)s
        );
        """,
        {
            "policy_uid": policy_uid,
            "intermediary_uid": intermediary_uid,
            "placement": placement,
        },
    )
    return


def update_application(
    application_uid: str,
    application_type: str,
    agency_uid: str,
    insured: Insured,
    fees: list,
    cursor: Cursor,
):
    cursor.execute(
        """
        update funnel.application (
        set   application_type = %(application_type)s
            , agency_uid = %(agency_uid)s
            , insured = %(insured)s
            , fees = %(fees)s
        )
        where application_uid = %(application_uid)s;
        """,
        {
            "application_uid": application_uid,
            "application_type": application_type,
            "agency_uid": agency_uid,
            "insured": insured.json(),
            "fees": "[" + ",".join([fee.json() for fee in fees]) + "]",
        },
    )
    return


def update_policy(
    policy_uid: str,
    application_uid: str,
    carrier_uid: str,
    policy_number: str,
    lob_uid: str,
    inception_date: date,
    expiration_date: date,
    policy_term: int,
    premium: decimal.Decimal,
    fees: list,
    minimum_earned_percent: decimal.Decimal,
    has_short_rate_terms: bool,
    has_filings: bool,
    cursor: Cursor,
) -> None:
    cursor.execute(
        """
        update funnel.policy
        set   application_uid = %(application_uid)s
            , carrier_uid = %(carrier_uid)s
            , policy_number = %(policy_number)s
            , lob_uid = %(lob_uid)s
            , inception_date = %(inception_date)s
            , expiration_date = %(expiration_date)s
            , policy_term = %(policy_term)s
            , premium = %(premium)s
            , fees = %(fees)s
            , minimum_earned_percent = %(minimum_earned_percent)s
            , has_short_rate_terms = %(has_short_rate_terms)s
            , has_filings = %(has_filings)s
        where policy_uid = %(policy_uid)s;
        """,
        {
            "policy_uid": policy_uid,
            "application_uid": application_uid,
            "carrier_uid": carrier_uid,
            "policy_number": policy_number,
            "lob_uid": lob_uid,
            "inception_date": inception_date,
            "expiration_date": expiration_date,
            "policy_term": policy_term,
            "premium": premium,
            "fees": "[" + ",".join([fee.json() for fee in fees]) + "]",
            "minimum_earned_percent": minimum_earned_percent,
            "has_short_rate_terms": has_short_rate_terms,
            "has_filings": has_filings,
        },
    )
    return


def validate_intermediary_numbering(intermediaries: Optional[list] = None) -> list:
    if intermediaries is None:
        return []
    if len(intermediaries) == 1:
        return intermediaries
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
