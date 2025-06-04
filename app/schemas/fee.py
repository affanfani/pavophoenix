import decimal

from .base import BaseDTO
from typing import Optional
from enum import Enum


class Fee(BaseDTO):
    amount: decimal.Decimal
    financed: Optional[bool] = None

class PolicyFeesDTO(BaseDTO):
    tax_stamp_fee: Optional[Fee] = Fee(amount=0)
    policy_fee: Optional[Fee] = Fee(amount=0)
    broker_fee: Optional[Fee] = Fee(amount=0)

class PolicyFeesServiceDTO(BaseDTO):
    tax_stamp_fee: Optional[float] = None
    policy_fee: Optional[float] = None
    broker_fee: Optional[float] = None

    def to_fee_details(self) -> list[dict]:
        details = []

        if self.policy_fee is not None:
            details.append({"policy_fee": self.policy_fee, "fee_type_id": 1})

        if self.broker_fee is not None:
            details.append({"broker_fee": self.broker_fee, "fee_type_id": 2})

        if self.tax_stamp_fee is not None:
             details.append({"tax_stamp_fee": self.tax_stamp_fee, "fee_type_id": 3})
        
        return details