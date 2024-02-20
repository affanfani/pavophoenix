from .base import BaseDTO

# REQUEST SCHEMAS
# ===================================================================================================

class PartnerRequestDTO(BaseDTO):
    name: str
    short_name: str
    scope_level: int



# RESPONSE SCHEMAS
# ===================================================================================================
    
class PartnerResponseDTO(BaseDTO):
    partner_uid: str
    name: str
    short_name: str
    client_secret: str
    scope_level: int