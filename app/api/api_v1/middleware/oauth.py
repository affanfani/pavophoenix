from datetime import datetime
import pytz

from typing import Callable, Optional

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from ..exceptions.exceptions import UnauthorizedException

from ..models.authentication.auth_token import AuthorizationToken

# We use this to extract the token from the request
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class OAuthMiddleware:
    def __init__(self):
        self = self

    async def __call__(self, token: str = Depends(oauth2_scheme)):
        token_data = await AuthorizationToken.get_token(token)
        
        token_status = await self.verify_token(token_data)
        if token_status == "NotFound":
            raise UnauthorizedException("Authentication failed")
        
        if token_status == "Expired":
            raise UnauthorizedException("Token expired")
        
        return token_data
    
    async def verify_token(self, token_data):
        if not token_data:
            return "NotFound"
        
        if pytz.utc.localize(token_data['expires_at']) < datetime.now(pytz.utc):
            return "Expired"
        
        return "Authenticated"
    
    async def verify_scopes(self, token_scopes, required_scopes):
        if not all(scope in token_scopes for scope in required_scopes):
            raise UnauthorizedException("Invalid scope")

oauth_middleware = OAuthMiddleware()
        
def require_scopes(allowed_scopes: list):
    def scope_checker(token_data: dict = Depends(oauth_middleware)):
        
        token_scopes = token_data['allowed_scopes']
        
        if isinstance(token_scopes, str):
            token_scopes = token_scopes.split()
        
        if "*:*" in token_scopes:
            pass
        else:    
            token_scopes_set = set(token_scopes)
            if not token_scopes_set.intersection(set(allowed_scopes)):
                raise UnauthorizedException("Invalid scope")
    
    return scope_checker