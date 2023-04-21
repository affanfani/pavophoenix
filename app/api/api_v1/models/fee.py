# OK
# TODO: consider removing any fee types that don't apply,
# so they don't show up in the docs
import decimal
from enum import Enum

from app.utils.io import PavoBase


class PolicyLevelFeeType(str, Enum):
    POLICY_FEE = "Policy Fee"
    TAX_STAMP_FEE = "Tax or Stamp Fee"
    BPOKER_FEE = "Broker Fee"
    INSPECTION_FEE = "Inspection Fee"


# OK
class ApplicationLevelFeeType(str, Enum):
    SETUP_FEE = "Setup Fee"
    DOC_STAMP_FEE = "Doc or Stamp Fee"


class PolicyLevelFeeQuote(PavoBase):
    type: PolicyLevelFeeType
    amount: decimal.Decimal
    financed: bool

    class Config:
        schema_extra = {
            "example": {"type": "Policy Fee", "amount": 20, "financed": False}
        }

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["financed"] = obj.financed
        return cls(d)


class ApplicationLevelFee(PavoBase):
    type: ApplicationLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    class Config:
        schema_extra = {"example": {"type": "Setup Fee", "amount": 0}}

    def amount_is_zero_or_positive(cls, v, values):
        if v is None:
            return 0

        if v < 0:
            raise ValueError(
                f"Fee amount ({v} for {values['type']}) cannot be less than zero."
            )

        return v

    def __init__(self, **data):
        super().__init__(**data)
        # _financed is currently set via overall rules
        # the rule is that application-level fees are not financed :)
        # rules could vary by provider in the future, but we do not expect this
        self._financed = False
        return

    @property
    def financed(self):
        return self._financed


class ApplicationLevelFeeQuote(PavoBase):
    type: ApplicationLevelFeeType
    amount: decimal.Decimal
    financed: bool

    class Config:
        schema_extra = {
            "example": {"type": "Setup Fee", "amount": 0, "financed": False}
        }

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["financed"] = obj.financed
        return cls(d)
