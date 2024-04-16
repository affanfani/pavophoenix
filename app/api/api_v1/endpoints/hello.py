import os
from datetime import date
from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
import xml.etree.ElementTree as ET

from app.api.api_v1.models.systems.pbs import (
    AuthenticationDTO,
    PolicyDTO,
    PolicyInfoDTO,
    TermsInfoDTO,
    QuoteInfoDTO,
    RequestOptionsDTO,
    DataDTO,
    RequestDTO
)

router = APIRouter()

@router.get("/", include_in_schema=False)
async def say_hello():
    
    auth = AuthenticationDTO(UserName="test", Password="Access1", PortfolioCode="PbsDev9", UserType="Full")
    policy = PolicyDTO(Policy_Number="tbi", Effective_Date=date(2012, 2, 25), Coverage_Code="gl", Policy_Term=12, Days_To_Cancel=0, Carrier_Code="c00003", Premium=1000, Earned_Taxes_Fees=0, Financed_Taxes_Fees=0, Return_Method="ShortRate")
    policy_info = PolicyInfoDTO(Policy_Count=1, Policies=[policy])
    terms_info = TermsInfoDTO(Rate_Chart="std", Earned_Broker_Fee=100, Financed_Broker_Fee=0)
    quote_info = QuoteInfoDTO(CustomerInfo={"Quoting_For": "a00012", "Name_1": "test123"}, PolicyInfo=policy_info, TermsInfo=terms_info)
    request_options = RequestOptionsDTO(ReturnQuoteInfo=True, ReturnPFA=False)
    data = DataDTO(QuoteInfo=quote_info, RequestOptions=request_options)
    request = RequestDTO(Authentication=auth, Data=data)
    
    response = request.for_xml()

    tree = ET.ElementTree(response)

    return tree
