from fastapi import APIRouter, Depends
from app.core.middleware.oauth import require_scopes
from sqlalchemy.orm import Session

from app.db.database import session_scope

from app.schemas.partner import PartnerRequestDTO
from app.services.partner import PartnerService

router = APIRouter()

@router.post("")
@router.post("/")
async def post_partner(
    partner: PartnerRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:partner", "*:api"]))
):
    partner_service = PartnerService(db, partner)
    
    return partner_service.create()