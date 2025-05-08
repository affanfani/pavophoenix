from typing import Optional

from pydantic import Field
from .base import BaseDTO

class CreditCardDTO(BaseDTO):
    account_holder: str
    card_number: str
    cvc: str
    expiration_month: str
    expiration_year: str
    zip_code: str

class BankAccountDTO(BaseDTO):
    account_holder: str
    account_number: str
    routing_number: str
    account_type: str
    
# REQUEST SCHEMAS
# ===================================================================================================

class PaymentRequestDTO(BaseDTO):
    application_uid: str
    payment_type: str
    payment_method: str
    credit_card: Optional[CreditCardDTO] = None
    bank_account: Optional[BankAccountDTO] = None
    notes: Optional[str] = None
    custom_amount: Optional[float] = None
    autopay: bool = False
    paid_by: Optional[str] = None
    first_cc: Optional[bool] = None
    first_cc_recurring: Optional[bool] = None
    transaction_id : Optional[str] = None
    unsubscribe_link: str
    mails_flag: bool
    
# RESPONSE SCHEMAS
# ===================================================================================================

class QuotePaymentInfoResponseDTO(BaseDTO):
    quote_uid: str
    quote_number: str
    status: str
    is_endorsement: bool
    down_payment_amount_due: Optional[float] = None
    monthly_payment_amount: Optional[float] = None

class PaymentInformationResponseDTO(BaseDTO):
    application_uid: str
    account_number: Optional[str] = None
    amount_due: Optional[float] = None
    current_amount_due: Optional[float] = None
    current_amount_due_type: Optional[str] = None
    due_date: Optional[str] = None
    quotes: Optional[list[QuotePaymentInfoResponseDTO]] = None
