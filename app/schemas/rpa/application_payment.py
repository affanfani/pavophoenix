from ..base import BaseDTO
from datetime import datetime
from decimal import Decimal
from pydantic import Field


class PaymentRequestDTO(BaseDTO):
    next_due_date: datetime = Field(..., alias='Next Due Date')
    late_fees: Decimal = Field(..., alias='Late fees')
    cancel_fees: Decimal = Field(..., alias='Cancel Fees')

class ApplicationPaymentRequestDTO(BaseDTO):
    quote_number: str
    payment_request: PaymentRequestDTO