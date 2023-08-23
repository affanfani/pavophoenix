from fastapi import APIRouter, Depends, status
from fastapi.responses import Response

from app.api.api_v1.middleware.jwt import assert_access_conditions
from ..models import application as app

router = APIRouter()


@router.post("/{uid}")
async def abandon_application(
    uid: str,
    jwt=Depends(assert_access_conditions(required_scopes=["post:abandon_application"])),
):
    await app.mark_application_abandoned(uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
