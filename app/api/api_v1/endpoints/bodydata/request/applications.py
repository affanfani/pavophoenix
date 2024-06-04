from pydantic import BaseModel, Field, constr
from typing import Optional

class ApplicationsRequest(BaseModel):
    partner_uid: str = Field(alias='partnerUID')
    agency_uid: str = Field(alias='agencyUID')
    search: Optional[str] = None
    limit: Optional[int] = 1000
    offset: Optional[int] = 0