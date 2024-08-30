from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.services.intermediary import IntermediaryService
from app.schemas.intermediary import IntermediaryRequestDTO

router = APIRouter()


@router.post("/list")
@router.post("/list/")
async def list_intermediaries(
    request: IntermediaryRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:intermediaries", "*:api"]))
):
    intermediary_service = IntermediaryService(db)

    return await intermediary_service.list(request)
