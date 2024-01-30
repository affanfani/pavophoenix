from pydantic import BaseModel, Field
from typing import List, Optional
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class Status(BaseModel):
    insuredSigned: bool
    brokerSigned: bool
    activated: bool
    intentToCancel: bool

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
    applications: List[Application]

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True
