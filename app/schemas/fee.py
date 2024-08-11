import decimal

from .base import BaseDTO
from typing import Optional


class Fee(BaseDTO):
    amount: decimal.Decimal
    financed: Optional[bool] = None

class PolicyFeesDTO(BaseDTO):
    tax_stamp_fee: Optional[Fee] = Fee(amount=0)
    policy_fee: Optional[Fee] = Fee(amount=0)
    broker_fee: Optional[Fee] = Fee(amount=0)