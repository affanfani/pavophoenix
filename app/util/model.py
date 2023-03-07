import re, decimal
from pydantic import BaseModel, EmailStr, validator
from typing import Optional, Literal
from enum import Enum
from datetime import date

# TODO: add unique IDs?

context = decimal.getcontext()
context.rounding = decimal.ROUND_HALF_UP


class GeoState(str, Enum):
    AL = "AL"  # Alabama
    AK = "AK"  # Alaska
    AZ = "AZ"  # Arizona
    AR = "AR"  # Arkansas
    AS = "AS"  # American Samoa  # TODO: supported?
    CA = "CA"  # California
    CO = "CO"  # Colorado
    CT = "CT"  # Connecticut
    DE = "DE"  # Delaware
    DC = "DC"  # District of Columbia
    FL = "FL"  # Florida
    GA = "GA"  # Georgia
    GU = "GU"  # Guam  # TODO: supported?
    HI = "HI"  # Hawaii
    ID = "ID"  # Idaho
    IL = "IL"  # Illinois
    IN = "IN"  # Indiana
    IA = "IA"  # Iowa
    KS = "KS"  # Kansas
    KY = "KY"  # Kentucky
    LA = "LA"  # Louisiana
    ME = "ME"  # Maine
    MD = "MD"  # Maryland
    MA = "MA"  # Massachusetts
    MI = "MI"  # Michigan
    MN = "MN"  # Minnesota
    MS = "MS"  # Mississippi
    MO = "MO"  # Missouri
    MT = "MT"  # Montana
    NE = "NE"  # Nebraska
    NV = "NV"  # Nevada
    NH = "NH"  # New Hampshire
    NJ = "NJ"  # New Jersey
    NM = "NM"  # New Mexico
    NY = "NY"  # New York
    NC = "NC"  # North Carolina
    ND = "ND"  # North Dakota
    MP = "MP"  # Northern Mariana Islands  # TODO: supported?
    OH = "OH"  # Ohio
    OK = "OK"  # Oklahoma
    OR = "OR"  # Oregon
    PA = "PA"  # Pennsylvania
    PR = "PR"  # Puerto Rico  # TODO: supported?
    RI = "RI"  # Rhode Island
    SC = "SC"  # South Carolina
    SD = "SD"  # South Dakota
    TN = "TN"  # Tennessee
    TX = "TX"  # Texas
    TT = "TT"  # Trust Territories  # TODO: supported?
    UT = "UT"  # Utah
    VT = "VT"  # Vermont
    VA = "VA"  # Virginia
    VI = "VI"  # Virgin Islands  # TODO: supported?
    WA = "WA"  # Washington
    WV = "WV"  # West Virginia
    WI = "WI"  # Wisconsin
    WY = "WY"  # Wyoming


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


class Address(BaseModel):
    address1: str
    address2: Optional[str] = None
    city: str
    state: GeoState
    zip: str

    @validator("zip")
    def zip_valid(cls, v):
        if not re.match(r"^\d{5}(?:-\d{4})?$", v):
            raise ValueError(
                "must match either 'ddddd' or 'ddddd-dddd', where d is a digit"
            )
        return v


class EntityAddresses(BaseModel):
    business: Address
    mailing: Optional[Address]


class InsuredAddresses(BaseModel):
    business: Address
    mailing: Optional[Address]
    riskMatchesBusinessAddress: bool
    risk: Optional[Address] = None

    @validator("risk")
    def risk_same_as_business(cls, v, values):
        if v is None and not values["riskMatchesBusinessAddress"]:
            raise ValueError(
                "if insured risk address does not match business address, risk address must be specified"
            )
        return v


class Contact(BaseModel):
    name: Optional[str]
    phone: Optional[str]  # TODO: consider validation for phones and faxes
    fax: Optional[str]
    email: Optional[EmailStr]


class RequiredContact(BaseModel):
    name: str
    phone: str  # TODO: consider validation for phones and faxes
    fax: Optional[str]
    email: EmailStr


class Entity(BaseModel):
    """For entities like Insurance Companies, General Agencies, and Brokers"""

    name: str
    addresses: EntityAddresses
    contact: Optional[Contact]
    searchCode: Optional[str]  # TODO: refactor; for now tightly coupled with FinancePro


class Insured(BaseModel):
    name: str
    dba: Optional[str]
    addresses: InsuredAddresses
    phone: str  # TODO: consider validation for phones and faxes
    fax: Optional[str]
    email: Optional[
        EmailStr
    ]  # TODO: reconsider. optional in Stetson sample; really optional?
    searchCode: Optional[str]  # TODO: refactor; for now tightly coupled with FinancePro


class Agency(BaseModel):
    name: str
    addresses: EntityAddresses
    contact: RequiredContact
    searchCode: Optional[str]  # TODO: refactor; for now tightly coupled with FinancePro


class PolicyLevelFee(BaseModel):
    type: PolicyLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    financed: Optional[bool]

    @validator("amount")
    def amount_is_zero(cls, v):
        if v is None:
            return decimal.Decimal(0)
        return v


class ApplicationLevelFee(BaseModel):
    type: ApplicationLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    financed: Optional[bool]

    @validator("amount")
    def amount_is_zero(cls, v):
        if v is None:
            return decimal.Decimal(0)
        return v


class Policy(BaseModel):
    insurerSameAsApplication: bool
    insurer: Optional[Entity] = None
    gaSameAsApplication: bool
    generalAgency: Optional[
        Entity
    ] = None  # TODO: consider business model *we* want to follow
    policyNumber: Optional[str] = "TBD"
    coverageType: Literal[
        "General Liability", "Commercial Property", "Package"
    ]  # TODO: refactor; short dummy list
    inceptionDate: date
    effectiveDate: date
    expirationDate: date
    policyTermMonths: int  # TODO: any validation of effectiveDate, expirationDate, and policyTermMonths?
    premium: decimal.Decimal
    minimumEarnedPercent: Optional[decimal.Decimal]
    fees: Optional[list[PolicyLevelFee]] = []
    hasShortRateTerms: bool
    pucFilings: bool

    @validator("insurer")
    def insurer_same_as_application(cls, v, values):
        if v is None and not values["insurerSameAsApplication"]:
            raise ValueError("insurer must be specified if not the same as application")
        return v

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        fee_types = [fee.type for fee in v]
        if len(set(fee_types)) != len(fee_types):
            raise ValueError("each fee type can be used only once per policy")
        return v


class Application(BaseModel):
    insured: Insured
    type: Literal["Commercial", "Personal"]
    isRenewal: bool  # TODO: do we need this?
    agency: Agency
    insurer: Entity
    generalAgency: Entity
    policies: list[Policy]
    fees: Optional[list[ApplicationLevelFee]] = []
    applicationDate: date  # TODO: date? timestamp?

    @validator("policies")
    def check_policies(cls, v, values):
        for policy in v:
            if policy.insurerSameAsApplication:
                policy.insurer = values["insurer"]
            if policy.gaSameAsApplication:
                policy.generalAgency = values["generalAgency"]
        return v

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        fee_types = [fee.type for fee in v]
        if len(set(fee_types)) != len(fee_types):
            raise ValueError("each fee type can be used only once")
        return v
