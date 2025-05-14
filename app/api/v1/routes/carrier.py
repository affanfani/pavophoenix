from fastapi import APIRouter, Body, Path, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.services.carrier import CarrierService
from app.schemas.carrier import CarrierRequestDTO
from app.repository.carrier_repository import CarrierRepository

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

@router.put("/carriers/{carrier_id}/approval")
def update_carrier_approval(
    carrier_id: int = Path(..., gt=0),
    approved: bool = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["approve:carriers", "*:api"]))
):
    carrier_repo = CarrierRepository(db)
    carrier_service = CarrierService(db=db, carrier_repo=carrier_repo)

    success = carrier_service.update_carrier_approval(carrier_id, approved)
    return {"carrier_id": carrier_id, "approved": approved, "success": success}


