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
    first_payment_due: str
    apr: Optional[decimal.Decimal] = None

class QuoteDTO(BaseDTO):
    uid: str
    verified: bool = False
    accepted: bool = False
    agreements: QuoteAgreementDTO
    provider: str
    provider_short_name: str
    quote_terms: QuoteTermsDTO