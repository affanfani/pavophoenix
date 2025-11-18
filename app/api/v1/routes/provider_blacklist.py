from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.provider.provider_agency import ProviderAgencyCreateRequestDTO, ProviderAgencyRequestDTO
from app.services.providers.provider_agency import ProviderAgencyService


router = APIRouter()

@router.post("/admin/{id}")
async def create_provider_blacklist(
    id: int,
    request: ProviderAgencyCreateRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:refresh_quote_accepted", "*:api"]))
):

    provider_agency_service = ProviderAgencyService(db)

    return await provider_agency_service.create_provider_blacklist(id, request)
