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
    first_cc: Optional[bool] = None
    first_cc_recurring: Optional[bool] = None
    transaction_id : Optional[str] = None
    paid_by: Optional[str] = None
    unsubscribe_link: str
    mails_flag: bool


class AddPaymentRequestDTO(BaseDTO):
    application_id:str
    quote_uid:str
    payment_type:str
    payment_method:str
    payment_amount:int
    paid_by:str
    fee:float
    
    
# RESPONSE SCHEMAS
# ===================================================================================================
