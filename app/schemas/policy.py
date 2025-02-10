import decimal

from pydantic import Field, model_validator

from .base import BaseDTO
from typing import Optional, Literal

from .fee import PolicyFeesDTO
from .intermediary import IntermediaryDTO
from .carrier import CarriersDTO

class PolicyDTO(BaseDTO):
    uid: Optional[str] = None
    policy_number: Optional[str] = None
    is_endorsement: Optional[bool] = False
    is_cancellation: Optional[bool] = False
    effective_date: str
    expiration_date: str
    policy_term: Optional[int] = None
    policy_term_unit: Optional[Literal["days", "months", "years"]] = "months"
    carrier_uid: Optional[str] = Field(None, alias="carrierUid")
    carrier: list[CarriersDTO] = None
    carrier_same_as_application: Optional[bool] = False
    intermediaries: list[IntermediaryDTO] = []
    line_of_business_uid: str = Field(..., alias='lobUid')
    premium: decimal.Decimal
    fees: Optional[PolicyFeesDTO] = None
    minimum_earned_percent: Optional[decimal.Decimal] = None
    days_to_cancel: Optional[int] = 10
    has_short_rate_terms: Optional[bool] = False
    has_filings: Optional[bool] = False
    auditable_policy: Optional[bool] = False
    direct_appointment: Optional[bool] = False
    custom_guid: Optional[str] = None
    description: Optional[str] = None
    
    def __init__(self, **data):
        alias_map = {
            'lobUID': 'line_of_business_uid',
            'lob_uid': 'line_of_business_uid',
            'lobUid': 'line_of_business_uid'
        }
        
        for alias, field in alias_map.items():
            if alias in data:
                data[field] = data.pop(alias)
        
        super().__init__(**data)
        if self.carrier_same_as_application:
            self.carrier_uid = None
        elif not self.carrier_uid and not len(self.carrier):
            raise ValueError(
                "if `carrier_same_as_application` is not True, "
                "you have to specify a carrier for the policy."
            )
        return
    
class PolicyEndorsementDTO(BaseDTO):
    lob_uid: str
    effective_date: str
    premium: Optional[float] = None
    description: Optional[str] = None
    fees: Optional[PolicyFeesDTO] = None