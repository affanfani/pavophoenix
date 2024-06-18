from fastapi import APIRouter, Depends
from app.core.middleware.oauth import require_scopes

from app.schemas.partner import PartnerRequestDTO
from app.services.partner import PartnerService

router = APIRouter()

@router.post("")
@router.post("/")
async def post_partner(
    partner: PartnerRequestDTO,
    _=Depends(require_scopes(["post:partner", "*:api"]))
):
    partner_service = PartnerService(partner)
    
    return partner_service.create()