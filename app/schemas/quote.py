import decimal

from .base import BaseDTO
from typing import Optional, Literal

class QuoteAgreementUrlDTO(BaseDTO):
    url: str

class QuoteAgreementDTO(BaseDTO):
    unsigned: QuoteAgreementUrlDTO
    signed: Optional[QuoteAgreementUrlDTO] = None

class QuoteTermsDTO(BaseDTO):
    due_at_signing: decimal.Decimal
    amount_financed: decimal.Decimal
    number_of_payments: int
    payment_amount: decimal.Decimal
    first_payment_due: Optional[str] = None
    effective_apr: Optional[decimal.Decimal] = None

class QuoteDTO(BaseDTO):
    uid: str
    endorsement_uid: Optional[str] = None
    status: Optional[str] = None
    verified: bool = True
    agreements: QuoteAgreementDTO
    provider: str
    provider_short_name: str
    provider_name: Optional[str] = None
    quote_number: str
    quote_id: Optional[str] = None
    account_number: Optional[str] = None
    quote_terms: QuoteTermsDTO

class AcceptQuoteDTO(BaseDTO):
    application_status: str
    dp_collected: bool

class SpecificQuoteData(BaseDTO):
    application_uid: str
    provider_uid: str
