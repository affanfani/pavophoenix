from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.services.carriers import CarriersService
from app.schemas.carrier import CarrierRequestDTO

router = APIRouter()


@router.get("/list")
@router.get("/list/")
async def list_carriers(
    request: CarrierRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:carriers", "*:api"]))
):
    carriers_service = CarriersService(db)

    return await carriers_service.list(request)
