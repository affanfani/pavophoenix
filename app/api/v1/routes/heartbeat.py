from fastapi import APIRouter, Depends
from app.core.middleware.oauth import require_scopes

router = APIRouter()

@router.get("")
@router.get("/")
async def heartbeat(
    _=Depends(require_scopes(["*:internal", "check:heartbeat"]))
):
    return {"status": "ok"}