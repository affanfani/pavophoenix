from datetime import datetime
import pytz

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from sqlalchemy.orm import Session

from app.db.database import session_scope

from app.utils.exceptions import UnauthorizedException

from app.models.oauth.authorization_token import AuthorizationToken

from app.services.oauth.token import TokenService

# We use this to extract the token from the request
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

class OAuthMiddleware:
    def __init__(self):
        self = self

    async def __call__(self, db: Session = Depends(session_scope), token: str = Depends(oauth2_scheme)):
        token_service = TokenService(db, token)
        token_data = await token_service.get_token()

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
            raise UnauthorizedException("Invalid scope 1")

oauth_middleware = OAuthMiddleware()
        
def require_scopes(allowed_scopes: list):
    def scope_checker(token_data: dict = Depends(oauth_middleware)):
        
        token_scopes = token_data['allowed_scopes']
        
        if isinstance(token_scopes, str):
            token_scopes = token_scopes.split(",")
        
        # Function to check if a given token scope matches any allowed scope
        def is_scope_allowed(token_scope, allowed_scopes):
            if token_scope == "*:*":
                return True
            
            token_action, token_resource = token_scope.split(":")
            
            for allowed_scope in allowed_scopes:
                allowed_action, allowed_resource = allowed_scope.split(":")
                
                action_match = (token_action == allowed_action) or (allowed_action == "*") or (token_action == "*")
                resource_match = (token_resource == allowed_resource) or (allowed_resource == "*") or (token_resource == "*")
                
                if action_match and resource_match:
                    return True
            return False
        
        # Check if any token scope matches the allowed scopes
        if not any(is_scope_allowed(scope, allowed_scopes) for scope in token_scopes):
            raise UnauthorizedException("Invalid scope 2")
    
    return scope_checker