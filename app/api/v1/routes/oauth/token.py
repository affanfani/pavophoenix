from fastapi import APIRouter

from app.services.oauth.token import TokenService
from app.schemas.token import TokenRequestDTO, RefreshTokenRequestDTO

router = APIRouter()

@router.post("/")
async def token(
    request: TokenRequestDTO,
):
    tokenService = TokenService()

    return await tokenService.create(request, "New")
    

@router.post("/refresh")
async def refresh_token(
    request: RefreshTokenRequestDTO,
):
    tokenService = TokenService()

    return await tokenService.create(request, "Refresh")
    