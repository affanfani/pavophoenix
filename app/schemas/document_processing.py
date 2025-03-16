from pydantic import BaseModel
from typing import Optional, Dict
from datetime import date
from decimal import Decimal

class DocumentProcessingRequest(BaseModel):
    bucket_name: str
    document_key: str
    output_bucket: Optional[str] = None
    output_prefix: Optional[str] = "output"

class InsuredInformation(BaseModel):
    insured_name: Optional[str] = "NOT FOUND"
    insured_email: Optional[str] = "NOT FOUND"
    insured_phone: Optional[str] = "NOT FOUND"
    address: Optional[str] = "NOT FOUND"
    city: Optional[str] = "NOT FOUND"
    state: Optional[str] = "NOT FOUND"
    zipcode: Optional[str] = "NOT FOUND"

class PolicyInformation(BaseModel):
    coverage_type: Optional[str] = "NOT FOUND"
    effective_date: Optional[str] = "NOT FOUND"
    policy_term_months: Optional[int] = None
    policy_premium: Optional[Decimal] = None
    taxes: Optional[Decimal] = None
    policy_fees: Optional[Decimal] = None
    insurance_company: Optional[str] = "NOT FOUND"
    wholesale_agent: Optional[str] = "NOT FOUND"
    broker_fees: Optional[Decimal] = None
    days_to_cancel: Optional[int] = None
    minimum_earned_premium: Optional[float] = None
    is_auditable: Optional[bool] = False
    is_short_rate_cancellation: Optional[bool] = False
    has_puc_dot_filing: Optional[bool] = False

class DocumentProcessingResponse(BaseModel):
    status: str
    message: str
    job_details: Dict
    insured_info: InsuredInformation
    policy_info: PolicyInformation 