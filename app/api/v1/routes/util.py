from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.util import CarrierAddressRequestDTO
from app.services.util import UtilService

router = APIRouter()

@router.get("/carrier_address")
@router.get("/carrier_address/")
async def get_carrier_address(
    request: CarrierAddressRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:carrier_address", "*:api"]))
):
    util_service = UtilService(db)
    
    return util_service.get_carrier_address(request)