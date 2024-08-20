from typing import Optional
from .base import BaseDTO

# REQUEST SCHEMAS
# ===================================================================================================

class CarrierAddressRequestDTO(BaseDTO):
    name: str
    state: Optional[str] = None

# RESPONSE SCHEMAS
# ===================================================================================================
