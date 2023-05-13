# NOTE all files in this directory should implement Connector
from typing import Optional, Literal
from ..systems import fp


# NOTE if you need to change any default FinancePro translator classes, subclass them here.
# be sure to check the docstring for the superclass for any other required changes.
# they will be very clearly outlined.


class InsuredDTO(fp.InsuredDTO):
    @classmethod
    def always_use_risk_address(cls):
        return True


class PolicyDTO(fp.PolicyDTO):
    PolicyType: Optional[
        Literal["Unspecified", "Normal", "Endorsement", "Additional"]
    ] = "Normal"


class QuoteDTO(fp.QuoteDTO):
    AccountType: Optional[
        Literal["Unspecified", "Commercial", "Personal"]
    ] = "Commercial"
    InsuredPaymentMethod: Optional[
        Literal["Unspecified", "Coupons", "ACH", "CreditCard", "Statements"]
    ] = "Unspecified"
    OverrideCalc: Optional[bool] = False
    Locked: Optional[bool] = False
    StateForLaws: Optional[
        Literal["Unspecified", "Agent", "Insured", "InsuredRisk", "Other"]
    ] = "InsuredRisk"

    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Insured"] = InsuredDTO
        classes["Policy"] = PolicyDTO
        return classes


class Data(fp.Data):
    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Quote"] = QuoteDTO
        return classes


class Connector(fp.Connector):
    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Data"] = Data
        return classes
