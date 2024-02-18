from fastapi import APIRouter

from app.schemas.partner import PartnerRequestDTO
from app.services.partner import PartnerService

router = APIRouter()

@router.post("/")
async def post_partner(
    partner: PartnerRequestDTO
):
    partnerService = PartnerService(partner)
    
    response = partnerService.create()
    return response