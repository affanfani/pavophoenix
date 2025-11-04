from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.provider.provider import ProviderRequestDTO
from app.services.provider import ProviderService

router = APIRouter()

@router.post("")
@router.post("/")
async def post_provider(
    provider: ProviderRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:provider", "*:api"]))
):
    provider_service = ProviderService(db, provider)
    
    return provider_service.create()