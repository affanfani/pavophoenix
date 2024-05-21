import decimal
from typing import Optional, Union
from enum import Enum
from pydantic import validator
from . import base


context = decimal.getcontext()
context.rounding = decimal.ROUND_HALF_UP


class PolicyLevelFeeType(str, Enum):
    POLICY_FEE = "Policy Fee"
    TAX_STAMP_FEE = "Tax or Stamp Fee"
    BROKER_FEE = "Broker Fee"
    INSPECTION_FEE = "Inspection Fee"


class Fee(base.DTO):
    amount: decimal.Decimal
    financed: Optional[bool]

class PolicyFeesDTO(base.DTO):
    tax_stamp_fee: Optional[Fee] = Fee(amount=0)
    policy_fee: Optional[Fee] = Fee(amount=0)
    broker_fee: Optional[Fee] = Fee(amount=0)

class PolicyLevelFee(base.PavoBase):
    type: PolicyLevelFeeType
    amount: Optional[decimal.Decimal]


class PolicyLevelFeeResponseDTO(PolicyLevelFee, base.DTO):
    # why not subclass the internal class and add defaults?
    amount: Optional[decimal.Decimal] = 0


class PolicyLevelFeeRequestDTO(PolicyLevelFeeResponseDTO):
    # why not subclass the response and add validation?
    @validator("amount")
    def amount_is_zero_or_positive(cls, v, values):
        return check_negative(v, values["type"])


class PolicyLevelFeeQuote(base.PavoBase):
    # no need for DTOs, strictly speaking
    # as for requests, we create these ourselves; they never come from anyone else currently
    # as for responses, they're the same as the internal representation. just not needed today.
    # feel free to add them
    type: PolicyLevelFeeType
    amount: decimal.Decimal
    financed: bool

    @classmethod
    def from_fee(cls, obj: PolicyLevelFee):
        """Currently the same rules for everyone, so it can be set with one simple method."""
        result = cls(
            **obj.dict(), financed=(obj.type == PolicyLevelFeeType.TAX_STAMP_FEE)
        )
        return result


class ApplicationLevelFeeType(str, Enum):
    SETUP_FEE = "Setup Fee"
    DOC_STAMP_FEE = "Doc or Stamp Fee"


class ApplicationLevelFee(base.PavoBase):
    type: ApplicationLevelFeeType
    amount: Optional[decimal.Decimal]


class ApplicationLevelFeeResponseDTO(ApplicationLevelFee, base.DTO):
    # why not subclass the internal class and add defaults?
    amount: Optional[decimal.Decimal] = 0


class ApplicationLevelFeeRequestDTO(ApplicationLevelFeeResponseDTO):
    # why not subclass the response and add validation?
    @validator("amount")
    def amount_is_zero_or_positive(cls, v, values):
        return check_negative(v, values["type"])


class ApplicationLevelFeeQuote(base.PavoBase):
    # no need for DTOs, strictly speaking
    # as for requests, we create these ourselves; they never come from anyone else currently
    # as for responses, they're the same as the internal representation. just not needed today.
    # feel free to add them
    type: ApplicationLevelFeeType
    amount: decimal.Decimal
    financed: bool

    @classmethod
    def from_fee(cls, obj: ApplicationLevelFee):
        """
        Currently the same rules for everyone, so it can be set with one simple method.
        (The rule is that application-level fees are not financed. :))
        """
        result = cls(**obj.dict(), financed=False)
        return result


def fees_to_record(
    fees: list[
        Union[
            PolicyLevelFee,
            PolicyLevelFeeQuote,
            ApplicationLevelFee,
            ApplicationLevelFeeQuote,
            None,
        ]
    ]
) -> str:
    """
    Turn a list of fees or fee quotes into a JSON string,
    for insertion into the database in the "fees" field of a table.
    This is a squirrely case that can't really go inside a pydantic class.
    """
    if not fees:
        return None

    inside_brackets = ",".join([fee.json() for fee in fees])
    result = f"[{inside_brackets}]"
    return result


def check_negative(v, fee_type) -> decimal.Decimal:
    if v is None:
        return 0

    if v < 0:
        raise ValueError(f"Fee amount ({v} for {fee_type}) cannot be less than zero.")

    return v
