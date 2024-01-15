import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from ...exceptions.exceptions import BadRequestException, InternalException

from ..bodydata.request.token import TokenRequest
from ..bodydata.request.refresh_token import RefreshTokenRequest
from ..bodydata.response.token import TokenResponse

from ...models.partner import Partner
from ...models.authentication.auth_token import AuthorizationToken

from app.utils import scopes
from app.utils.strings import verify_hashed_string, generate_token

router = APIRouter()

@router.post("/")
async def token(
    request: TokenRequest,
):
    client_id = request.client_id
    client_secret = request.client_secret
    grant_type = request.grant_type
    scope = request.scope

    if grant_type == 'access_token':
        partner = await Partner.get_partner(client_id)
        if not partner:
            raise BadRequestException("Invalid credentials")
        
        print(partner['client_secret'])
        if not verify_hashed_string(client_secret, partner['client_secret']):
            raise BadRequestException("Invalid credentials")

        partner_scopes = partner['allowed_scopes']
        if not scopes.has_scope(scope, partner_scopes):
            raise BadRequestException("Invalid scope")
            
        access_token = generate_token(32)
        refresh_token = generate_token(32)
        
        response_body = TokenResponse(
            accessToken = access_token,
            refreshToken = refresh_token,
            scope = scope,
            expiresIn = 3600,
            tokenType = "Bearer",
        ).json(by_alias=True)

        await AuthorizationToken.save_token(client_id, access_token, scope, refresh_token)
        
        # set all other access tokens for that partner to expire
        await AuthorizationToken.expire_tokens(client_id, access_token)
        
        return HTMLResponse(content=response_body, status_code=200)
    else:
        raise BadRequestException("Invalid grant type")
    

@router.post("/refresh")
async def refresh_token(
    request: RefreshTokenRequest,
):
    client_id = request.client_id
    refresh_token = request.refresh_token
        
    partner = await Partner.get_partner(client_id)
    if not partner:
        raise BadRequestException("Invalid Refresh Token")
    
    token = await AuthorizationToken.get_token_by_client(client_id)
    if not refresh_token == token['refresh_token']:
        raise BadRequestException("Invalid Refresh Token")

    new_access_token = generate_token(32)
    new_refresh_token = generate_token(32)

    scope = token['allowed_scopes']
    
    response_body = TokenResponse(
        accessToken = new_access_token,
        refreshToken = new_refresh_token,
        scope = scope,
        expiresIn = 3600,
        tokenType = "Bearer",
    ).json(by_alias=True)

    # set all other access tokens for that partner to expire
    await AuthorizationToken.expire_tokens(client_id, new_access_token)
    
    await AuthorizationToken.save_token(client_id, new_access_token, scope ,new_refresh_token)
    
    return HTMLResponse(content=response_body, status_code=200)
    