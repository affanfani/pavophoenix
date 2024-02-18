from typing import Optional
from .base import BaseDTO

# REQUEST SCHEMAS
# ===================================================================================================

class PartnerRequestDTO(BaseDTO):
    name: str
    short_name: str
    allowed_scopes: str



# RESPONSE SCHEMAS
# ===================================================================================================
    
class PartnerResponseDTO(BaseDTO):
    partner_uid: str
    name: str
    short_name: str
    client_secret: Optional[str] = None
    allowed_scopes: Optional[str] = None
    message: Optional[str] = None