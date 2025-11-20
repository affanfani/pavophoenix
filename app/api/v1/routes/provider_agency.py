from typing import Optional
from decimal import Decimal
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.provider.provider_agency import ProviderAgencyCreateRequestDTO, ProviderAgencyRequestDTO
from app.services.providers.provider_agency import ProviderAgencyService
from app.core.log import logger


router = APIRouter()

@router.post("/admin")
async def create_provider_agency(
    request: ProviderAgencyCreateRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:create_provider_agency", "*:api"]))
):

    provider_agency_service = ProviderAgencyService(db)

    return await provider_agency_service.create_provider_agency(request)


@router.put("/admin/{id}")
async def update_provider_agency_by_id(
    id: int, 
    request: ProviderAgencyRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["put:update_provider_agency_by_id", "*:api"]))
): 
    provider_agency_service = ProviderAgencyService(db)
    
    return await provider_agency_service.update_provider_agency_by_id(id, request)

