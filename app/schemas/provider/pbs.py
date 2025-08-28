from typing import List, Optional

from pydantic import Field

from ..base import XMLBase

class AuthenticationDTO(XMLBase):
    UserName: str
    Password: str
    PortfolioCode: str
    UserType: str

class CustomerInfoDTO(XMLBase):
    Quoting_For: str
    Name_1: str
    Name_2: Optional[str] = ""
    Name_3: Optional[str] = ""
    Address_Name: Optional[str] = ""
    Address_Line_1: str
    Address_Line_2: Optional[str] = ""
    Address_Line_3: Optional[str] = ""
    City: str
    Region: str
    Country: Optional[str] = ""
    Postal_Code: str
    Address_IsMailing: bool
    Additional_Address_Line_1: Optional[str] = ""
    Additional_Address_Line_2: Optional[str] = ""
    Additional_Address_Line_3: Optional[str] = ""
    Additional_City: Optional[str] = ""
    Additional_Region: Optional[str] = ""
    Additional_Country: Optional[str] = ""
    Additional_Postal_Code: Optional[str] = ""
    Additional_Address_IsMailing: bool
    Drivers_License: Optional[str] = ""
    Tax_Id: Optional[str] = ""
    E_Mail: Optional[str] = ""
    Main_Fax: Optional[str] = ""
    Main_Phone: Optional[str] = ""
    Home_Phone: Optional[str] = ""
    Agent_Code: Optional[str] = ""
    Agent_Name: str
    Agent_Address: str
    Agent_City: str
    Agent_Region: str
    Agent_Postal_Code: str
    Agent_Phone: Optional[str] = ""
    Agent_External_ID: Optional[str] = ""
    Quote_Profile: str
    Quote_Configuration: Optional[str] = ""
    Is_Renewal: Optional[str] = ""
    WhichPage: Optional[str] = ""
    Bank_Name: Optional[str] = ""
    Routing_Number: Optional[str] = ""
    Account_Number: Optional[str] = ""
    Account_Type: Optional[str] = ""
    Old_Account_Number: Optional[str] = ""

class PolicyDTO(XMLBase):
    Policy_Number: Optional[str] = ""
    Effective_Date: str
    Coverage_Code: str
    Policy_Term: str
    Days_To_Cancel: str
    Carrier_Code: Optional[str] = ""
    Carrier_Name: Optional[str] = ""
    Carrier_Address: Optional[str] = ""
    Carrier_City: Optional[str] = ""
    Carrier_Region: Optional[str] = ""
    Carrier_Postal_Code: Optional[str] = ""
    Carrier_Country: Optional[str] = ""
    Carrier_Phone: Optional[str] = ""
    Carrier_External_ID: Optional[str] = ""
    GA_Code: Optional[str] = ""
    GA_Name: Optional[str] = ""
    GA_Address: Optional[str] = ""
    GA_City: Optional[str] = ""
    GA_Region: Optional[str] = ""
    GA_Postal_Code: Optional[str] = ""
    GA_Country: Optional[str] = ""
    GA_Phone: Optional[str] = ""
    SL1_Code: Optional[str] = ""
    SL1_Name: Optional[str] = ""
    SL1_Address: Optional[str] = ""
    SL1_City: Optional[str] = ""
    SL1_Region: Optional[str] = ""
    SL1_Postal_Code: Optional[str] = ""
    SL1_Country: Optional[str] = ""
    SL2_Code: Optional[str] = ""
    SL2_Name: Optional[str] = ""
    SL2_Address: Optional[str] = ""
    SL2_City: Optional[str] = ""
    SL2_Region: Optional[str] = ""
    SL2_Postal_Code: Optional[str] = ""
    SL2_Country: Optional[str] = ""
    SL3_Code: Optional[str] = ""
    SL3_Name: Optional[str] = ""
    SL3_Address: Optional[str] = ""
    SL3_City: Optional[str] = ""
    SL3_Region: Optional[str] = ""
    SL3_Postal_Code: Optional[str] = ""
    SL3_Country: Optional[str] = ""
    SL4_Code: Optional[str] = ""
    SL4_Name: Optional[str] = ""
    SL4_Address: Optional[str] = ""
    SL4_City: Optional[str] = ""
    SL4_Region: Optional[str] = ""
    SL4_Postal_Code: Optional[str] = ""
    SL4_Country: Optional[str] = ""
    Premium: str
    Earned_Taxes_Fees: str = "0.00"
    Financed_Taxes_Fees: str = "0.00"
    Return_Method: str
    Minimum_Earned_Premium_Percent: Optional[str] = ""
    Commission_Percent: Optional[str] = ""
    Is_Assigned_Risk: Optional[str] = ""
    Is_Auditable: Optional[str] = ""
    Is_Filing: Optional[str] = ""

class PolicyInfoDTO(XMLBase):
    Policy_Count: str
    Policy: List[PolicyDTO]

class TermsInfoDTO(XMLBase):
    Rate_Chart: Optional[str] = ""
    Quoting_For_ReferralFeePlan_Name: Optional[str] = ""
    Agent_ReferralFeePlan_Name: Optional[str] = ""
    Earned_Broker_Fee: str = "0.00"
    Financed_Broker_Fee: str = "0.00"
    Down_Payment_Percent: str = "0.00"
    Number_Of_Installments: str = "0"

class QuoteInfoDTO(XMLBase):
    CustomerInfo: CustomerInfoDTO
    PolicyInfo: PolicyInfoDTO
    TermsInfo: TermsInfoDTO

class RequestOptionsDTO(XMLBase):
    ReturnQuoteInfo: bool
    ReturnPFA: bool

class DataDTO(XMLBase):
    QuoteInfo: QuoteInfoDTO
    RequestOptions: RequestOptionsDTO

class PBSRequestDTO(XMLBase):
    Authentication: AuthenticationDTO
    Data: DataDTO
