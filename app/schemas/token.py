from typing import Optional
from pydantic import constr

from .base import BaseDTO

# REQUEST SCHEMAS
# ===================================================================================================

class TokenRequestDTO(BaseDTO):
    client_id: str
    client_secret: str
    grant_type: str # 'access_token'
    scope: constr(strict=True, min_length=1)

class RefreshTokenRequestDTO(BaseDTO):
    client_id: str
    refresh_token: str



# RESPONSE SCHEMAS
# ===================================================================================================
    
class TokenResponseDTO(BaseDTO):
    access_token: str
    refresh_token: str
    expires_in: int
    scope: str
    token_type: str