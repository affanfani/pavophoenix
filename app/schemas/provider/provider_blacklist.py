from typing import Optional
from pydantic import BaseModel

    
class ProviderBlacklistCreateRequestDTO(BaseModel):
    provider_uid: str
    record_uid: str
    
class ProviderBlacklistRequestDTO(BaseModel):        
    deleted_at: Optional[str] = None