from pydantic import BaseModel, Field, constr

class ApplicationsRequest(BaseModel):
    partner_uid: str = Field(alias='partnerUID')
    agency_uid: str = Field(alias='agencyUID')