from fastapi import APIRouter, Body, Path, Depends
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.repository.intermediary_repository import IntermediaryRepository
from app.schemas.intermediary import IntermediaryRequestDTO, ApprovalBody, IntermediariersEditRequestDTO
from app.services.intermediary import IntermediaryService


router = APIRouter()

@router.get("/list")
@router.get("/list/")
async def list_intermediaries(
    request: IntermediaryRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:intermediaries", "*:api"]))
):
    intermediary_repo = IntermediaryRepository(db)
    intermediary_service = IntermediaryService(db, intermediary_repo)

    return await intermediary_service.list(request)

@router.post("/activeinactiveintermediaries")
async def active_inactive_intermediaries(
    request: IntermediariersEditRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["active_inactive_intermediaries:intermediaries", "*:api"]))
):  
    """
    Endpoint to retrieve a list of active and inactive intermediaries based on the provided filters.

    This POST endpoint accepts a request body with filtering parameters, uses a CarrierRepository
    and IntermediaryService to process the request, and returns the filtered carrier data.

    Authorization scopes required:
        - "active_inactive_intermediaries:intermediaries" or
        - "*:api"

    Args:
        request (IntermediariersEditRequestDTO): DTO containing filtering options like limit, offset, name, and count.
        db (Session): Database session dependency.
        _ : Security dependency ensuring the caller has appropriate scopes.

    Returns:
        JSON response with the list of carriers matching the filters or related metadata.
    """   
    intermediary_repo = IntermediaryRepository(db)
    intermediary_service = IntermediaryService(db, intermediary_repo)

    return await intermediary_service.active_inactive_intermediaries(request)

@router.put("/{intermediary_uid}/approval")
async def update_intermediary_approval(
    intermediary_uid: str = Path(...),
    approval_body: ApprovalBody = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["update:intermediary_approval", "*:api"]))
):
    """
    Update the approval status of an intermediary.

    This endpoint allows authorized users to approve or reject an intermediary by updating
    its approval status in the system.

    Args:
        intermediary_uid (str): The unique identifier of the intermediary to be updated.
        approval_body (ApprovalBody): The payload containing the approval status (True or False).
        db (Session): SQLAlchemy session injected by dependency for database access.
        _ (Any): Dependency to ensure the required scopes are present.

    Returns:
        dict: A dictionary containing the intermediary UID, the approval status, and the success flag.
    """
    intermediary_repo = IntermediaryRepository(db)
    intermediary_service = IntermediaryService(db=db, intermediary_repo=intermediary_repo)

    success = await intermediary_service.update_intermediary_approval(intermediary_uid, approval_body.approved)
    return {"intermediary_uid": intermediary_uid, "approved": approval_body.approved, "success": success}