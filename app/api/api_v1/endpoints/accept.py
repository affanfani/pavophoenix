from fastapi import APIRouter, status
from fastapi.responses import Response
from ..models import quote as qt

router = APIRouter()


@router.post("/{uid}")
async def accept_quote(uid: str):
    await qt.mark_quote_accepted(uid)

    # TODO!! JONAH add your awesome signature flow code here
    # (or refer to it from elsewhere, of course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
