import json

from fastapi import APIRouter, HTTPException, Form
from fastapi.responses import HTMLResponse

from ...exceptions.exceptions import BadRequestException, InternalException

from ..bodydata.request.token import TokenRequest
from ..bodydata.request.refresh_token import RefreshTokenRequest
from ..bodydata.response.token import TokenResponse

from ...models.partner import Partner
from ...models.authentication.auth_token import AuthorizationToken

from app.utils.scopes import has_scope, has_embed_scope
from app.utils.strings import verify_hashed_string, generate_token

router = APIRouter()

@router.post("/")
@router.post("")
async def token(
    request: TokenRequest = None,
    client_id: str = Form(None),
    client_secret: str = Form(None),
    grant_type: str = Form(None),
    scope: str = Form(None)
):
    if request:
        client_id = request.client_id
        client_secret = request.client_secret
        grant_type = request.grant_type
        scopes = request.scope
    else:
        if client_id is None or client_secret is None or grant_type is None or scope is None:
            raise HTTPException(status_code=400, detail="Missing form data")
        else:
            scopes = scope

    if grant_type == 'access_token' or grant_type == 'client_credentials':
        partner = await Partner.get_partner(client_id)
        if not partner:
            raise BadRequestException("Invalid credentials")
        
        if not verify_hashed_string(client_secret, partner['client_secret']):
            raise BadRequestException("Invalid credentials")

        partner_scopes = partner['allowed_scopes']
        scope_embed = False # we have a scope that is part of the embed scopes
        scope_api = False # we have a scope that is part of the api scopes
        for scope in [item.strip() for item in scopes.split(",")]:
            if "*:*" in partner_scopes:
                pass
            elif not has_scope(scope, partner_scopes):
                raise BadRequestException("Invalid scope")
            
            if has_scope(scope):
                scope_api = True
            
            if has_embed_scope(scope):
                scope_embed = True

        # An access_token can only be generate for the Embed OR the API.  Not both !!
        # When a partner is using our Embed, they will need to request 2 different access_tokens
        # One for the Embed and one for the API
        if scope_api and scope_embed:
                raise BadRequestException("Invalid scope both")
            
        access_token = generate_token(32)
        refresh_token = generate_token(32)
        
        response_body = TokenResponse(
            access_token = access_token,
            refresh_token = refresh_token,
            scope = scope,
            expires_in = 3600,
            token_type = "Bearer",
        ).json(by_alias=True)

        await AuthorizationToken.save_token(client_id, access_token, scope, refresh_token)
        
        # set all other access tokens for that partner to expire
        await AuthorizationToken.expire_tokens(client_id, access_token)
        
        return HTMLResponse(content=response_body, status_code=200)
    else:
        raise BadRequestException("Invalid grant type")
    

@router.post("/refresh")
@router.post("/refresh/")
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
    