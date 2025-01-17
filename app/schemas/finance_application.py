import decimal

from .base import BaseDTO
from typing import Optional, Literal
from pydantic import field_validator

from app.utils.validators import validate_email


class AddressDTO(BaseDTO):
    address_uid: Optional[str] = None
    address1: str
    address2: Optional[str] = None
    city: str
    state: str
    zip: str

class ContactDTO(BaseDTO):
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None

class AgencyDTO(BaseDTO):
    uid: str
    reference: Optional[str] = None
    name: str
    contact: ContactDTO
    address: AddressDTO

class InsuredDTO(BaseDTO):
    uid: str
    reference: Optional[str] = None
    name: str
    dba: Optional[str] = None
    business_address: AddressDTO
    risk_address: Optional[AddressDTO] = None
    contact: ContactDTO

class CarrierDTO(BaseDTO):
    uid: str
    name: str
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None

class IntermediaryDTO(BaseDTO):
    uid: str
    name: str
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None

class LineOfBusinessDTO(BaseDTO):
    uid: str
    name: Optional[str] = None

class FeeDTO(BaseDTO):
    amount: decimal.Decimal
    financed: Optional[bool] = None

class FeesDTO(BaseDTO):
    tax_stamp_fee: Optional[FeeDTO] = FeeDTO(amount=0)
    policy_fee: Optional[FeeDTO] = FeeDTO(amount=0)
    broker_fee: Optional[FeeDTO] = FeeDTO(amount=0)

class PolicyDTO(BaseDTO):
    uid: str
    policy_number: Optional[str] = None
    carrier: CarrierDTO
    intermediary: Optional[IntermediaryDTO] = None
    line_of_business: LineOfBusinessDTO
    effective_date: str
    expiration_date: str
    policy_term: Optional[int] = None
    premium: decimal.Decimal
    fees: FeesDTO
    minimum_earned_percent: Optional[decimal.Decimal] = None
    days_to_cancel: Optional[int] = 10
    has_short_rate_terms: Optional[bool] = False
    has_filings: Optional[bool] = False
    auditable_policy: Optional[bool] = False


# FINANCE APPLICATION
# ===================================================================================================

class FinanceApplicationDTO(BaseDTO):
    application_id: int
    replace_existing_quotes: bool = True
    broker_email: Optional[str] = None
    agency: AgencyDTO
    insured: InsuredDTO
    policies: list[PolicyDTO]

# RESPONSE SCHEMAS
# ===================================================================================================
class QuoteTermsDTO(BaseDTO):
    due_at_signing: decimal.Decimal
    amount_financed: decimal.Decimal
    number_of_payments: int
    payment_amount: decimal.Decimal
    first_payment_due: Optional[str] = None
    effective_apr: Optional[decimal.Decimal] = None
    interest_rate: Optional[decimal.Decimal] = None
    finance_charge: Optional[decimal.Decimal] = None
    fee: Optional[decimal.Decimal] = None

class QuoteDTO(BaseDTO):
    uid: Optional[str] = None
    provider_uid: str
    accepted: bool = False
    quote_url: Optional[str] = None
    pfa_binary: Optional[bytes] = None
    quote_id: str
    external_identifiers: Optional[dict] = None
    quote_terms: QuoteTermsDTO

class FinanceApplicationResponseDTO(FinanceApplicationDTO, BaseDTO):
    quote: list[QuoteDTO]