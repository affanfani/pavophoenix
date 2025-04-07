from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.services.carrier import CarrierService
from app.schemas.carrier import CarrierRequestDTO

router = APIRouter()


@router.get("/list")
@router.get("/list/")
async def list_carriers(
    request: CarrierRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:carriers", "*:api"]))
):
    carrier_service = CarrierService(db)

    return await carrier_service.list(request)
