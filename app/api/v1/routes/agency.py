from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.agency import AgencyRequestDTO
from app.services.agency import AgencyService


router = APIRouter()

@router.post("")
@router.post("/")
async def post_agency(
    agency: AgencyRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:agency", "*:api"]))
):
    agency_service = AgencyService(db, agency)
    
    return agency_service.create()