from fastapi import APIRouter
from ..models import quote as qt
from app.utils import io

router = APIRouter()


@router.get("/{uid}")
async def get_application(uid: str) -> qt.Agreements:
    # TODO SOON add query string where you can request the signed, the unsigned, or both
    agreements = await qt.get_agreements(uid)
    return agreements
