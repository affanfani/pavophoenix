import json
from datetime import datetime, timedelta
import pytz
from app.db.database import session_scope

from app.utils.scopes import has_overlap_or_wildcard

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app.utils.exceptions import BadRequestException

from app.schemas.token import TokenRequestDTO, TokenResponseDTO, RefreshTokenRequestDTO

from app.models.partner import Partner
from app.models.oauth.authorization_token import AuthorizationToken

from app.utils.scopes import validate_requested_scopes
from app.utils.strings import verify_hashed_string, generate_token

router = APIRouter()

class TokenService:    
    def __init__(self, authToken: AuthorizationToken = None):
        self.authToken = authToken

    
    async def create(self, request: TokenRequestDTO, type="New") -> TokenResponseDTO:
        
        if type == "New" and not request.grant_type == 'access_token':
            raise BadRequestException("Invalid grant type")
        
        with session_scope() as db_session:
            partner = db_session.query(Partner).filter(Partner.partner_uid == request.client_id).first()
            
            if not partner:
                raise BadRequestException("Invalid credentials" if type == "New" else "Invalid Refresh Token")
            
            if type == "New":
                if not verify_hashed_string(request.client_secret, partner.client_secret):
                    raise BadRequestException("Invalid credentials")

                requested_scopes = validate_requested_scopes(request.scope, partner.scope_level.allowed_scopes)
            elif type == "Refresh":
                token = db_session.query(AuthorizationToken) \
                    .filter(
                        AuthorizationToken.partner_uid == request.client_id,
                        AuthorizationToken.refresh_token == request.refresh_token,
                        AuthorizationToken.expires_at > datetime.now(pytz.utc)
                ).first()

                if not token: 
                    raise BadRequestException("Invalid Refresh Token")
                
                requested_scopes = token.allowed_scopes
                
            access_token = generate_token(32)
            refresh_token = generate_token(32)
            
            new_token = AuthorizationToken(
                partner_uid = request.client_id,
                token = access_token,
                allowed_scopes = requested_scopes,
                expires_at = datetime.now(pytz.utc) + timedelta(seconds=3600),
                refresh_token = refresh_token
            )
            
            db_session.add(new_token)

            # set all other access tokens for that partner to expire
            await self.expire_tokens(request.client_id, requested_scopes, db_session)
            
        response_body = TokenResponseDTO(
            accessToken = access_token,
            refreshToken = refresh_token,
            scope = requested_scopes,
            expiresIn = 3600,
            tokenType = "Bearer",
        ).json()

        return HTMLResponse(content=response_body, status_code=200)
    
    
    async def get_token(self):
        with session_scope() as db_session:
            data = db_session.query(AuthorizationToken).filter(AuthorizationToken.token == self.authToken).first()
            if data:
                return {
                    "allowed_scopes": data.allowed_scopes,
                    "refresh_token": data.refresh_token,
                    "expires_at": data.expires_at
                }
    
    async def expire_tokens(self, partner_uid: str, requested_scopes: str, db_session = None):
        """
        Expires active tokens for a given partner that have overlapping scopes with the requested token.
        """
        # Split requested scopes into a set for easy comparison
        requested_scopes_set = set(requested_scopes.split(","))

        # Query for active tokens for the partner
        active_tokens = db_session.query(AuthorizationToken).filter(
            AuthorizationToken.partner_uid == partner_uid,
            AuthorizationToken.expires_at > datetime.now(pytz.utc),  # Active tokens
        ).all()

        for token in active_tokens:
            # Split the token's scopes into a set
            token_scopes_set = set(token.allowed_scopes.split(","))
            
            # Check for overlap between the token's scopes and the requested scopes
            if has_overlap_or_wildcard(token_scopes_set, requested_scopes_set):
                # Update the token to expire it immediately or at a specific time
                token.expires_at = datetime.now(pytz.utc)

        