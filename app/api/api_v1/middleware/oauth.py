from datetime import datetime
import pytz

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from ..exceptions.exceptions import UnauthorizedException

from ..models.authentication.auth_token import AuthorizationToken

# We use this to extract the token from the request
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class OAuthMiddleware:
    def __init__(self):
        self = self

    async def __call__(self, token: str = Depends(oauth2_scheme)):
        token_status = await self.verify_token(token)
        if token_status == "NotFound":
            raise UnauthorizedException("Authentication failed")
        
        if token_status == "Expired":
            raise UnauthorizedException("Token expired")
        
        return True
    
    async def verify_token(self, token: str):
        # do something to verify the token
        token = await AuthorizationToken.get_token(token)
        if not token:
            return "NotFound"
        if pytz.utc.localize(token['expires_at']) < datetime.now(pytz.utc):
            return "Expired"
        return "Authenticated"