from .base import BaseDTO
from typing import Optional, Literal
from pydantic import field_validator
from datetime import datetime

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
    
    @field_validator("insured_signature_email")
    def validate_insured_signature_email(cls, v):
        return check_email(v, "insured_signature_email")
    
    @field_validator("broker_email")
    def validate_broker_email(cls, v):
        return check_email(v, "broker_email")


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
    id: int
    application_id: int
    name: str
    type: str
    url: str
    created_at: str


class ApplicationFilesListResponseDTO(BaseDTO):
    count: int
    files: list[ApplicationFileResponseDTO]

def check_email(
        v: str, field_name: str
    ) -> str:
        if v is None:
            return v
        v = v.lower()
        if not validate_email(v):
            raise ValueError("Invalid email address for field {field_name}")
        return v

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
