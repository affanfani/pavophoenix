from typing import Optional
from pydantic import BaseModel

    
class ProviderAgencyCreateRequestDTO(BaseModel):
    provider_uid: str
    agency_uid: str
    reference: str
    username: Optional[str] = None
    password: Optional[str] = None
    finance_broker_fee_approval: Optional[int]
    deleted_at: Optional[str] = None
    
class ProviderAgencyRequestDTO(BaseModel):    
    reference: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    finance_broker_fee_approval: Optional[int]
    deleted_at: Optional[str] = None
