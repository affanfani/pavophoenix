from .base import BaseDTO
from typing import Optional, Literal, List, Union
from pydantic import Field, field_validator, EmailStr
from datetime import datetime
from decimal import Decimal

from .insured import InsuredDTO
from .policy import PolicyDTO, PolicyEndorsementDTO
from .quote import QuoteDTO

from app.utils.validators import validate_email

class EndorsementDTO(BaseDTO):
    uid: Optional[str] = None
    is_cancellation: Optional[bool] = False
    policies: list[PolicyEndorsementDTO]
    quotes: list[dict] = []

# REQUEST SCHEMAS
# ===================================================================================================
class ApplicationRequestDTO(BaseDTO):
    id: Optional[int] = None
    uid: Optional[str] = None
    insured_uid: Optional[str] = None
    partner_uid: str
    agency_uid: str
    broker_email: Optional[str] = None
    type: Optional[Literal["Commercial", "Personal"]] = "Commercial"
    is_endorsement: Optional[bool] = None
    is_cancellation: Optional[bool] = None
    insured: InsuredDTO
    carrier_uid: Optional[str] = None
    policies: list[PolicyDTO]
    insured_signature_email: Optional[str] = None
    confirmation_date: Optional[datetime] = None
    custom_guid: Optional[str] = None
    created_by: Optional[int] = None
    firstlink_provider: Optional[bool] = None

class PatchApplicationStatusDTO(BaseDTO):
    uid: str
    status: str

class ApplicationListRequestDTO(BaseDTO):
    partner_uid: str
    agency_uid: str
    filter: Optional[dict] = {}
    limit: Optional[int] = 1000
    offset: Optional[int] = 0
    count: Optional[bool] = False

class EndorsementRequestDTO(EndorsementDTO, BaseDTO):
    agency_uid: str

class ApplicationFileRequestDTO(BaseDTO):
    application_uid: str
    name: str
    type: str
    url: str

class ApplicationFileUpdateRequestDTO(BaseDTO):
    file_type: str

class UpdateStatusRequestDTO(BaseDTO):
    applicationUid: str
    applicationStatus: str    

# RESPONSE SCHEMAS
# ===================================================================================================
class ApplicationResponseDTO(ApplicationRequestDTO, BaseDTO):
    quotes: Optional[list[QuoteDTO]] = None
    endorsements: Optional[list[EndorsementDTO]] = []
    status: Optional[str] = None
    custom_amount: Optional[bool] = False
    broker_email: Optional[str] = None
    payment_url: Optional[str] = None

class EndorsementResponseDTO(EndorsementRequestDTO, BaseDTO):
    uid: str

class ApplicationListResponseDTO(BaseDTO):
    count: int
    applications: list[ApplicationResponseDTO]

class ApplicationFileResponseDTO(BaseDTO):
    id: Optional[int] = None
    application_id: int
    name: str
    type: str
    url: Optional[str] = None
    created_at: str


class ApplicationFilesListResponseDTO(BaseDTO):
    count: int
    files: list[ApplicationFileResponseDTO]

class RenewQuoteRequest(BaseDTO):
    provider_short_name: str
    partner_uid: str
        
class SendQuoteRequestDTO(BaseDTO):
    email: Optional[str] = None


class ApplicationNoteCreateDTO(BaseDTO):
    application_uid: str
    text: str
    user_id: int
    name: Optional[str] = None 
    is_admin: Optional[bool] = None
    agency_name: Optional[str] = None
    deleted_at:  Optional[str] = None
    deleted_by:  Optional[str] = None


class DeleteNoteRequest(BaseDTO):
    user_id: int

class DeleteDisbursementRequest(BaseDTO):
    user_id: int

class ApplicationDisbursementDTO(BaseDTO):
    application_uid: str
    amount: float
    fees: float
    user_id: int
    pay_to: str
    payment_sent_on: datetime
    policy_uid: str
    endorsement_uid: Optional[str]= None
    notes: Optional[str] = None

class AdminAddressIdDTO(BaseDTO):
    address1: Optional[str]
    address2: Optional[str]
    zip: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: Optional[str]        

class AdminInsuredIdDTO(BaseDTO):
    insured_uid: str
    name: str
    dba: Optional[str]
    business_address_uid: str
    contact_uid: str
    contact_name: Optional[str]
    contact_email: Optional[str]
    contact_phone: Optional[str]
    contact_fax: Optional[str]
    business_address: AdminAddressIdDTO

class AdminLineOfBusinessIdDTO(BaseDTO):
    uid: str
    name: str

class AdminIntermediaryIdDTO(BaseDTO):
    uid: str
    name: str
    
class AdminCarrierIdDTO(BaseDTO):
    uid: str
    name: str

class AdminFeeDTO(BaseDTO):
    fee_type_name: str
    fee_amount: float
    
class AdminProviderIdDTO(BaseDTO):
    uid: str
    name: str    
        
class AdminPolicyIdDTO(BaseDTO):
    policy_uid: str
    policy_number: Optional[str]
    line_of_business: AdminLineOfBusinessIdDTO
    intermediary: AdminIntermediaryIdDTO
    effective_date: datetime
    expiration_date: datetime
    carrier: AdminCarrierIdDTO
    fees: list[AdminFeeDTO]
    premium: Decimal
    minimum_earned_percent: Decimal
    policy_term: int
    policy_term_unit: str
    has_short_rate_terms: bool
    days_to_cancel: int
    has_filings: bool
    auditable_policy: bool
    created_at: datetime
    updated_at: Optional[datetime]

class AdminEndorsementIdDTO(BaseDTO):
    endorsement_uid: str
    policies: List[AdminPolicyIdDTO] = []
    policy_uid: Optional[str]     
    effective_date: Optional[datetime]
    premium: Optional[float]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    fees: List[AdminFeeDTO]


    expiration_date: Optional[datetime]
    minimum_earned_percent: Optional[float]
    days_to_cancel: Optional[int]
    auditable_policy: Optional[bool]
    has_filings: Optional[bool]
    has_short_rate_terms: Optional[bool]


    carrier_name: Optional[str]
    line_of_business_name: Optional[str]
    intermediary_name: Optional[str]
    down_payment: Optional[float] = None
    
    external_identifiers: Optional[dict] = None
    quote_number: Optional[str] = None
    
    
    
class AdminPolicyDTO(BaseDTO):
    policy_uid: str
    effective_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None
    premium: Optional[float] = None
    minimum_earned_percent: Optional[float] = None
    days_to_cancel: Optional[int] = None
    auditable_policy: Optional[bool] = None
    has_filings: Optional[bool] = None
    has_short_rate_terms: Optional[bool] = None
    carrier_name: Optional[str] = None
    line_of_business_name: Optional[str] = None
    intermediary_name: Optional[str] = None
    fees: List[AdminFeeDTO] = []
    

class AdminEndorsementIdsDTO(BaseDTO):
    endorsement_uid: str
    policies: List[AdminPolicyDTO] = []
    effective_date: Optional[datetime]
    premium: Optional[float]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
    fees: List[AdminFeeDTO]


    expiration_date: Optional[datetime]
    minimum_earned_percent: Optional[float]
    days_to_cancel: Optional[int]
    auditable_policy: Optional[bool]
    has_filings: Optional[bool]
    has_short_rate_terms: Optional[bool]


    carrier_name: Optional[str]
    line_of_business_name: Optional[str]
    intermediary_name: Optional[str]
    down_payment: Optional[float] = None    
    
    
class AdminQuoteIdDTO(BaseDTO):
    quote_uid: str
    quote_id: Optional[str] = None
    provider: AdminProviderIdDTO
    external_identifiers: str
    apr: Optional[Union[Decimal, float, str]]
    interest_rate: Optional[Union[Decimal, float, str]]
    finance_charge: Optional[Union[Decimal, float, str]]
    fee: Optional[Union[Decimal, float, str]]
    due_at_signing: Optional[Union[Decimal, float, str]]
    amount_financed: Optional[Union[Decimal, float, str]]
    payment_amount: Optional[Union[Decimal, float, str]]
    number_of_payments: Optional[int]
    first_payment_due: Optional[datetime]
    quote_url: Optional[str]
    status: Optional[str]
    endorsement_uid: Optional[str]
   
class AdminFileIdDTO(BaseDTO):
    id: Optional[int] = None
    name: str
    file_type: str
    created_at: datetime
    url: Optional[str]
    
class AdminPaymentIdDTO(BaseDTO):
    payment_data: Optional[dict]
    endorsements: Optional[List[AdminEndorsementIdDTO]] = None

class AdminApplicationDTO(BaseDTO):
    id: int
    application_uid: str
    version_id: int
    custom_guid: Optional[str]
    application_type: str
    agency_uid: str
    agency_name: str
    insured_uid: str
    abandoned: bool
    broker_signature_email: Optional[str] = None
    insured_signature_email: Optional[str] = None
    broker_email: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    deleted_at: Optional[datetime]
    application_status: str
    status_created_at: datetime
    status_updated_at: Optional[datetime]
    insured: AdminInsuredIdDTO
    policies: List[AdminPolicyIdDTO]
    endorsements: List[AdminEndorsementIdDTO]
    quotes: List[AdminQuoteIdDTO]
    file: Optional[list[AdminFileIdDTO]]
    payments: Optional[AdminPaymentIdDTO] = None


class AdminApplicationsDTO(BaseDTO):
    id: int
    application_uid: str
    version_id: int
    custom_guid: Optional[str]
    application_type: str
    agency_uid: str
    agency_name: str
    insured_uid: str
    abandoned: bool
    broker_signature_email: Optional[str] = None
    insured_signature_email: Optional[str] = None
    broker_email: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    deleted_at: Optional[datetime]
    application_status: str
    status_created_at: datetime
    status_updated_at: Optional[datetime]
    insured: AdminInsuredIdDTO
    policies: List[AdminPolicyIdDTO]
    endorsements: List[AdminEndorsementIdsDTO]
    quotes: List[AdminQuoteIdDTO]
    file: Optional[list[AdminFileIdDTO]]
    payments: Optional[AdminPaymentIdDTO] = None