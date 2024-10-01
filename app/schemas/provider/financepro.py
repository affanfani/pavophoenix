import decimal

from typing import Optional, Any, Literal, Generator
from datetime import datetime, date

from ..base import XMLBase

class LoginDTO(XMLBase):
    FirstName: Optional[str] = None
    LastName: Optional[str] = None
    Email: Optional[str] = None
    Phone: Optional[str] = None
    LoginName: Optional[str] = None
    LoginPassword: Optional[str] = None
    UserID: Optional[int] = None

class AuthHeaderDTO(XMLBase):
    Key: Optional[str] = None
    Login: Optional[LoginDTO] = None
    SiteID: Optional[int] = None
    LogImport: Optional[bool] = True

class BaseCompanyDTO(XMLBase):
    TerritoryID: Optional[int] = None
    Name: Optional[str] = None
    SearchCode: Optional[str] = None
    ContactName: Optional[str] = None
    Phone: Optional[str] = None
    Fax: Optional[str] = None
    Email: Optional[str] = None
    Address1: Optional[str] = None
    Address2: Optional[str] = None
    City: Optional[str] = None
    State: Optional[str] = None
    Zip: Optional[str] = None
    Country: Optional[str] = "US"
    ExternalCompanyGuid: Optional[str] = None  # guid in the docs

class IntermediaryDTO(BaseCompanyDTO):
    pass

class InsuranceCompanyDTO(BaseCompanyDTO):
    pass

class AgencyDTO(BaseCompanyDTO):
    AddIfNotFound: Optional[bool] = True
    OwnerSearchCode: Optional[str] = None

class InsuredDTO(XMLBase):
    SearchCode: Optional[str] = None
    Name: Optional[str] = None
    Address1: Optional[str] = None
    Address2: Optional[str] = None
    City: Optional[str] = None
    State: Optional[str] = None
    Country: Optional[str] = "US"
    Zip: Optional[str] = None
    Phone: Optional[str] = None
    Fax: Optional[str] = None
    Email: Optional[str] = None
    FEIN: Optional[str] = None
    DateOfBirth: Optional[str] = None
    DUNS: Optional[str] = None
    AgentCustomerID: Optional[str] = None
    YearsInBusiness: Optional[decimal.Decimal] = None # double in the docs
    DBAName: Optional[str] = None
    ContactName: Optional[str] = None
    Notes: Optional[str] = None
    InsuredExternalGuid: Optional[str] = None  # guid in the docs
    UseRiskAddress: Optional[bool] = None
    RiskAddress1: Optional[str] = None
    RiskAddress2: Optional[str] = None
    RiskCity: Optional[str] = None
    RiskState: Optional[str] = None
    RiskCountry: Optional[str] = "US"
    RiskZip: Optional[str] = None

class PolicyDTO(XMLBase):
    SiteID: Optional[int] = None
    ID: Optional[int] = None
    ReferenceNumber: Optional[str] = None
    InsuranceCompanyID: Optional[int] = None
    GeneralAgentID: Optional[int] = None
    BrokerID: Optional[int] = None
    InceptionDate: Optional[date] = None
    ExpirationDate: Optional[date] = None
    PolicyNumber: Optional[str] = None
    CoverageType: Optional[str] = None
    GrossPremium: Optional[decimal.Decimal] = None
    MinEarnedPercent: Optional[decimal.Decimal] = None # NOTE "double" in FinancePro docs
    MinDownPayPercent: Optional[decimal.Decimal] = None  # NOTE "double" in FinancePro docs
    PolicyFee: Optional[decimal.Decimal] = None
    PolicyTerm: Optional[decimal.Decimal] = None
    MinDownPayment: Optional[decimal.Decimal] = None
    TaxStampFee: Optional[decimal.Decimal] = None
    BrokerFee: Optional[decimal.Decimal] = None
    InspectionFee: Optional[decimal.Decimal] = None
    UnearnedFees: Optional[decimal.Decimal] = None
    DownPayment: Optional[decimal.Decimal] = None
    AmountFinanced: Optional[decimal.Decimal] = None
    DateEntered: Optional[date] = None
    PolicyType: Optional[Literal["Unspecified", "Normal", "Endorsement", "Additional"]] = "Normal"
    EnteredByUserID: Optional[int] = None
    EnteredByUserName: Optional[str] = None
    FLDocStampFee: Optional[decimal.Decimal] = None
    ShortRate: Optional[bool] = False
    Auditable: Optional[bool] = False
    CancelTerms: Optional[int] = None
    PUCFilings: Optional[bool] = False
    AccountPolicyID: Optional[int] = None
    LastModifiedByUserID: Optional[int] = None
    LastModifiedDate: Optional[date] = None
    QuoteID: Optional[int] = None
    ActivatedPolicyID: Optional[int] = None
    InsuranceCompany: Optional[InsuranceCompanyDTO] = None
    GeneralAgency: Optional[IntermediaryDTO] = None
    Broker: Optional[IntermediaryDTO] = None

class ArrayOfPolicyDTO(XMLBase):
    Policy: list[PolicyDTO]

class QuoteDTO(XMLBase):
    QuoteNumber: Optional[str] = None
    Agency: Optional[AgencyDTO] = None
    Insured: Optional[InsuredDTO] = None
    ReferenceNumber: Optional[str] = None
    AccountType: Optional[
        Literal["Unspecified", "Commercial", "Personal"]
    ] = "Commercial"
    PaymentFrequency: Optional[
        Literal[
            "Unspecified",
            "Monthly",
            "Quarterly",
            "SemiAnnual",
            "MonthlyPrePayDown",
            "MonthlyPostPayDown",
            "Annual",
        ]
    ] = "Monthly"
    InsuredPaymentMethod: Optional[
        Literal["Unspecified", "Coupons", "ACH", "CreditCard", "Statements"]
    ] = "Unspecified"
    SetupFee: Optional[decimal.Decimal] = None
    OverrideCalc: Optional[bool] = False
    EqualPayments: Optional[bool] = False
    Renewal: Optional[bool] = None
    NumberOfPayments: Optional[int] = None
    NumPaymentsTowardsDown: Optional[int] = None
    AmountFinanced: Optional[decimal.Decimal] = None
    EqualPayments: Optional[bool] = False
    DownPayment: Optional[decimal.Decimal] = None
    PaymentAmount: Optional[decimal.Decimal] = None
    InterestRate: Optional[decimal.Decimal] = None  # double in the docs
    FirstPaymentDue: Optional[date] = None
    EffectiveAPR: Optional[decimal.Decimal] = None  # double in the docs
    DocStampFee: Optional[decimal.Decimal] = None
    BaseInterestRate: Optional[decimal.Decimal] = None  # double in the docs
    ExternalQuoteGuid: Optional[str] = None  # guid in the docs
    Locked: Optional[bool] = False
    AltFinanceAgreementURL: Optional[str] = None
    ReturnActivatedAccountURL: Optional[str] = None
    CalculateQuote: Optional[bool] = True
    OriginationState: Optional[str] = None
    StateForLaws: Optional[
        Literal["Unspecified", "Agent", "Insured", "InsuredRisk", "Other"]
    ] = "InsuredRisk"
    TotalGrossPremium: Optional[decimal.Decimal] = None
    RateTableName: Optional[str] = None
    EffectiveDate: Optional[date] = None
    FinanceCharge: Optional[decimal.Decimal] = None
    AgentCompensation: Optional[decimal.Decimal] = None
    Policies: Optional[ArrayOfPolicyDTO] = None
    SaveQuote: Optional[bool] = True
    PrevailFee: Optional[decimal.Decimal] = None
    FundingDelayDays: Optional[int] = None

class QuoteIDDTO(XMLBase):
    quoteID: int


# RESPONSE SCHEMAS
# ===================================================================================================

class ImporterErrorDTO(XMLBase):
    ErrorCode: Optional[str]
    Description: Optional[str]
    Message: Optional[str]
    Severity: Optional[
        Literal[
            "Unspecified",
            "Minor",
            "Major",
            "Fatal",
        ]
    ]

class ErrorDTO(ImporterErrorDTO):
    PolicyID: Optional[int]

class ArrayOfErrorDTO(XMLBase):
    Error: list[ErrorDTO]

class QuoteResponseDTO(XMLBase):
    QuoteID: Optional[int]
    ImportID: Optional[int]
    Errors: Optional[ArrayOfErrorDTO]
    RedirectURL: Optional[str]
    ImporterKey: Optional[str]
    Quote: Optional[QuoteDTO]
