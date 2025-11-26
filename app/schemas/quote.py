import decimal

from .base import BaseDTO
from pydantic import BaseModel
from typing import Optional, Literal
from datetime import datetime, date
from decimal import Decimal
from fastapi import UploadFile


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

class QuoteDTORefresh(BaseDTO):
    quote_uid: str
    application_id: int
    provider_uid: str
    quote_id: str
    endorsement_uid: Optional[str] = None
    apr: Optional[Decimal] = None
    interest_rate: Optional[Decimal] = None
    finance_charge: Optional[Decimal] = None
    fee: Optional[Decimal] = None
    due_at_signing: Optional[Decimal] = None
    amount_financed: Optional[Decimal] = None
    payment_amount: Optional[Decimal] = None
    number_of_payments: Optional[int] = None
    first_payment_due: Optional[date] = None
    external_identifiers: Optional[str] = None
    status: Optional[str] = None
    status_details: Optional[str] = None
    quote_url: str
    verified: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

class ApplicationDTORefreshQuote(BaseDTO):
    quote_id: Optional[str] = None
    
class UpdateQuoteDTO(BaseModel):
    quote_id: Optional[str] = None
    quote_number: Optional[str]
    apr: Optional[Decimal]
    amount_financed: Optional[Decimal] 
    finance_charge: Optional[Decimal]   
    due_at_signing: Optional[Decimal]
    first_payment_due: Optional[datetime]    
    number_of_payments: Optional[int]
    payment_amount: Optional[Decimal]
    external_identifiers: Optional[str] = None
    upload_file_base64: Optional[str] = None
    account_number: Optional[str] = None
    