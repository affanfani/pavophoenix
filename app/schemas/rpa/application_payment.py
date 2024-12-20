from ..base import BaseDTO
from typing import Literal, Optional
from datetime import datetime
from decimal import Decimal


class PaymentRequestDTO(BaseDTO):
    id: Optional[int] = None
    application_id: int
    fee_type: Literal['late', 'cancel']
    next_due_date: datetime
    amount: Decimal 
    paid: Optional[bool]

class QuoteNUmber(BaseDTO):
    quote_number: Optional[str] = None


class ApplicationPaymentRequestDTO(BaseDTO):
    quote_number = QuoteNUmber
    payment_request = PaymentRequestDTO