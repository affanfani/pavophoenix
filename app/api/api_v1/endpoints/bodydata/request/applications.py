from pydantic import BaseModel, Field, constr
from typing import Optional

class ApplicationsRequest(BaseModel):
    partner_uid: str = Field(alias='partnerUID')
    agency_uid: str = Field(alias='agencyUID')
    broker_email: Optional[str] = None
    search: Optional[str] = None
    limit: Optional[int] = 1000
    offset: Optional[int] = 0