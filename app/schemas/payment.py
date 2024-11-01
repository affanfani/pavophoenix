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
    application_uid: Optional[str] = None
    payment_type: Optional[str] = None
    payment_method: Optional[str] = None
    credit_card: Optional[CreditCardDTO] = None
    bank_account: Optional[BankAccountDTO] = None
    notes: Optional[str] = None
    custom_amount: Optional[float] = None
    autopay: Optional[bool] = False
# RESPONSE SCHEMAS
# ===================================================================================================
