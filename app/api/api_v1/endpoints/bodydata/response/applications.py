from pydantic import BaseModel, Field
from typing import List, Optional
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class Status(BaseModel):
    quoteSelected: bool = False
    insuredSigned: bool = False
    brokerSigned: bool = False
    activated: bool = False
    latePayment: bool = False
    intentToCancel: bool = False
    cancelled: bool = False

class Application(BaseModel):
    uid: str
    insuredName: str
    carrierName: Optional[str]
    policyLOBs: str
    carriers: Optional[str]
    provider: Optional[str]
    status: Status

class ApplicationsResponse(BaseModel):
    partnerUID: str
    agencyUID: str
    count: int
    applications: List[Application]

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True
