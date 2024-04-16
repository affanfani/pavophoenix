from datetime import date
from lxml import etree

from .. import (
    base
)

class AuthenticationDTO(base.XMLBase):
    UserName: str
    Password: str
    PortfolioCode: str
    UserType: str

class PolicyDTO(base.XMLBase):
    Policy_Number: str
    Effective_Date: date
    Coverage_Code: str
    Policy_Term: int
    Days_To_Cancel: int
    Carrier_Code: str
    Premium: float
    Earned_Taxes_Fees: float
    Financed_Taxes_Fees: float
    Return_Method: str

class PolicyInfoDTO(base.XMLBase):
    Policy_Count: int
    Policies: list[PolicyDTO]

    def for_xml(self):
        return {
            "Policy_Count": self.Policy_Count,
            "Policies": [policy.for_xml() for policy in self.Policies]
        }

class TermsInfoDTO(base.XMLBase):
    Rate_Chart: str
    Earned_Broker_Fee: float
    Financed_Broker_Fee: float

class QuoteInfoDTO(base.XMLBase):
    xmlns: str = "TemporaryQuote"
    CustomerInfo: dict
    PolicyInfo: PolicyInfoDTO
    TermsInfo: TermsInfoDTO

class RequestOptionsDTO(base.XMLBase):
    ReturnQuoteInfo: bool
    ReturnPFA: bool

class DataDTO(base.XMLBase):
    QuoteInfo: QuoteInfoDTO
    RequestOptions: RequestOptionsDTO

class RequestDTO(base.XMLBase):
    Authentication: AuthenticationDTO
    Data: DataDTO

    @property
    def required(self):
        return ['Authentication', 'Data']