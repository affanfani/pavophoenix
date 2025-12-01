from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.provider.provider_blacklist import ProviderBlacklistCreateRequestDTO, ProviderBlacklistRequestDTO
from app.services.providers.provider_blacklist import ProviderBlacklistService


router = APIRouter()

@router.post("/admin")
async def create_provider_blacklist(
    request: ProviderBlacklistCreateRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:create_provider_blacklist", "*:api"]))
):

    provider_blacklist_service = ProviderBlacklistService(db)

    return await provider_blacklist_service.create_provider_blacklist(request)


@router.put("/admin/{id}")
async def update_provider_blacklist_by_id(
    id: int, 
    request: ProviderBlacklistRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:update_provider_blacklist_by_id", "*:api"]))
): 
    provider_blacklist_service = ProviderBlacklistService(db)
    
    return await provider_blacklist_service.update_provider_blacklist_by_id(id, request)


@router.delete("/admin/provider_uid/{provider_uid}/record_uid/{record_uid}")
async def delete_provider_blacklist_by_provider_uid(
    provider_uid: str, 
    record_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["delete:delete_provider_blacklist_by_provider_uid", "*:api"]))   
):
    provider_blacklist_service = ProviderBlacklistService(db)
    
    return await provider_blacklist_service.delete_provider_blacklist_by_provider_uid(provider_uid, record_uid)
