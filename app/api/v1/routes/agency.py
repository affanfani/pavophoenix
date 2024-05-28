from fastapi import APIRouter, Depends
from app.core.middleware.oauth import require_scopes

from app.schemas.agency import AgencyRequestDTO
from app.services.agency import AgencyService

router = APIRouter()

@router.post("/")
async def post_agency(
    agency: AgencyRequestDTO,
    _=Depends(require_scopes(["post:agency", "*:api"]))
):
    agency_service = AgencyService(agency)
    
    return agency_service.create()