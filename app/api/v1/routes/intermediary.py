from fastapi import APIRouter, Body, Path, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.services.intermediary import IntermediaryService
from app.schemas.intermediary import IntermediaryRequestDTO, ApprovalBody
from app.repository.intermediary_repository import IntermediaryRepository

router = APIRouter()


@router.get("/list")
@router.get("/list/")
async def list_intermediaries(
    request: IntermediaryRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:intermediaries", "*:api"]))
):
    intermediary_service = IntermediaryService(db)

    return await intermediary_service.list(request)

@router.put("/{intermediary_uid}/approval")
async def update_intermediary_approval(
    intermediary_uid: str = Path(...),
    approval_body: ApprovalBody = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["update:intermediary_approval", "*:api"]))
):
    intermediary_repo = IntermediaryRepository(db)
    intermediary_service = IntermediaryService(db=db, intermediary_repo=intermediary_repo)

    success = await intermediary_service.update_intermediary_approval(intermediary_uid, approval_body.approved)
    return {"intermediary_uid": intermediary_uid, "approved": approval_body.approved, "success": success}