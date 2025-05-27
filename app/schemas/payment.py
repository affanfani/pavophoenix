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
    quote_uid: Optional[str] = None
    payment_type: str
    payment_method: str
    credit_card: Optional[CreditCardDTO] = None
    bank_account: Optional[BankAccountDTO] = None
    notes: Optional[str] = None
    paid_amount: Optional[float] = None
    autopay: bool = False
    paid_by: Optional[str] = None
    first_cc: Optional[bool] = None
    first_cc_recurring: Optional[bool] = None
    transaction_id : Optional[str] = None
    unsubscribe_link: str
    mails_flag: bool
    
# RESPONSE SCHEMAS
# ===================================================================================================

class AmountPaymentInDTO(BaseDTO):
    amount: float
    ach_fee: Optional[float] = None
    credit_card_fee: Optional[float] = None

class QuotePaymentInfoResponseDTO(BaseDTO):
    quote_uid: str
    quote_number: str
    status: str
    is_endorsement: bool = False
    pfa_url: Optional[str] = None
    down_payment_amount_due: Optional[float] = None
    down_payment_amount: Optional[float] = None
    monthly_payment_amount: Optional[float] = None

class PaymentInformationResponseDTO(BaseDTO):
    application_uid: str
    account_number: Optional[str] = None
    quote_uid: Optional[str] = None
    amount_due: Optional[float] = None
    late_fee: Optional[float] = None
    cancellation_fee: Optional[float] = None
    current_amount_due: Optional[AmountPaymentInDTO] = None
    current_amount_due_type: Optional[str] = None
    due_date: Optional[str] = None
    quotes: Optional[list[QuotePaymentInfoResponseDTO]] = None
