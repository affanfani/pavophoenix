from fastapi import APIRouter, status  # , Depends, HTTPException
from fastapi.responses import Response

from ..models import application as app

router = APIRouter()

@router.post("/{uid}", include_in_schema=False)
async def abandon_application(
    uid: str,
):

    await app.mark_application_abandoned(uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
