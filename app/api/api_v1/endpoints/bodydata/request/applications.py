from pydantic import BaseModel, Field, constr
from typing import Optional

class ApplicationsRequest(BaseModel):
    partner_uid: str = Field(alias='partnerUID')
    agency_uid: str = Field(alias='agencyUID')
    filter: Optional[dict] = {}
    limit: Optional[int] = 1000
    offset: Optional[int] = 0
    count: Optional[bool] = False