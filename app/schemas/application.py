from .base import BaseDTO
from typing import Optional, Literal
from pydantic import field_validator

from .insured import InsuredDTO
from .policy import PolicyDTO
from .quote import QuoteDTO

from app.utils.validators import validate_email

# REQUEST SCHEMAS
# ===================================================================================================
class ApplicationRequestDTO(BaseDTO):
    uid: Optional[str] = None
    partner_uid: str
    agency_uid: str
    type: Optional[Literal["Commercial", "Personal"]] = "Commercial"
    is_endorsement: Optional[bool] = None
    is_cancellation: Optional[bool] = None
    insured: InsuredDTO
    carrier_uid: Optional[str] = None
    policies: list[PolicyDTO]
    broker_signature_email: Optional[str] = None
    insured_signature_email: Optional[str] = None
    custom_guid: Optional[str] = None

    @field_validator("broker_signature_email")
    def validate_broker_signature_email(cls, v):
        return check_email(v, "broker_signature_email")
    
    @field_validator("insured_signature_email")
    def validate_insured_signature_email(cls, v):
        return check_email(v, "insured_signature_email")


class PatchApplicationStatusDTO(BaseDTO):
    uid: str
    status: str

class ApplicationListRequestDTO(BaseDTO):
    partner_uid: str
    agency_uid: str


# RESPONSE SCHEMAS
# ===================================================================================================
class ApplicationResponseDTO(ApplicationRequestDTO, BaseDTO):
    quotes: Optional[list[QuoteDTO]] = None
    agreement_status: Optional[str] = None

class ApplicationListResponseDTO(BaseDTO):
    applications: list[ApplicationResponseDTO]


def check_email(
        v: str, field_name: str
    ) -> str:
        if v is None:
            return v
        v = v.lower()
        if not validate_email(v):
            raise ValueError("Invalid email address for field {field_name}")
        return v