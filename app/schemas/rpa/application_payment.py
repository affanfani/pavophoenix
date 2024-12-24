from ..base import BaseDTO
# from typing import Literal, Optional
from datetime import datetime
from decimal import Decimal
from pydantic import Field


class PaymentRequestDTO(BaseDTO):
    # id: Optional[int] = None
    # application_id: Optional[int] = None
    # fee_type: Literal['late', 'cancel']
    # next_due_date: datetime
    # amount: Optional[Decimal] = None 
    # paid: Optional[bool] = None
    next_due_date: datetime = Field(..., alias='Next Due Date')
    late_fees: Decimal = Field(..., alias='Late fees')
    cancel_fees: Decimal = Field(..., alias='Cancel Fees')

class ApplicationPaymentRequestDTO(BaseDTO):
    quote_number: str
    payment_request: PaymentRequestDTO