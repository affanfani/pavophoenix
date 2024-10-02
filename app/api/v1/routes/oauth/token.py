from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.services.oauth.token import TokenService
from app.schemas.token import TokenRequestDTO, RefreshTokenRequestDTO
from app.db.database import session_scope

router = APIRouter()

@router.post("/")
async def token(
    request: TokenRequestDTO,
    db: Session = Depends(session_scope),
):
    print("Session in route:", db)
    tokenService = TokenService(db)

    return await tokenService.create(request, "New")
    

@router.post("/refresh")
async def refresh_token(
    request: RefreshTokenRequestDTO,
    db: Session = Depends(session_scope),
):
    tokenService = TokenService()

    return await tokenService.create(request, "Refresh")
    