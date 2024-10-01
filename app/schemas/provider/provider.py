from ..base import BaseDTO

# REQUEST SCHEMAS
# ===================================================================================================

class ProviderRequestDTO(BaseDTO):
    name: str
    short_name: str

# RESPONSE SCHEMAS
# ===================================================================================================
    
class ProviderResponseDTO(BaseDTO):
    provider_uid: str
    name: str
    short_name: str