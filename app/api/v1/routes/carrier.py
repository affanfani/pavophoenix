from fastapi import APIRouter, Body, Path, Depends
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.repository.carrier_repository import CarrierRepository
from app.schemas.carrier import CarrierRequestDTO, ApprovalBody, CarriersEditRequestDTO
from app.services.carrier import CarrierService


router = APIRouter()

@router.get("/list")
@router.get("/list/")
async def list_carriers(
    request: CarrierRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:carriers", "*:api"]))
):    
    carrier_repo = CarrierRepository(db)
    carrier_service = CarrierService(db, carrier_repo)

    return await carrier_service.list(request)

@router.post("/activeinactivecarriers")
async def active_inactive_carriers(
    request: CarriersEditRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["active_inactive_carriers:carriers", "*:api"]))
):   
    """
    Endpoint to retrieve a list of active and inactive carriers based on the provided filters.

    This POST endpoint accepts a request body with filtering parameters, uses a CarrierRepository
    and CarrierService to process the request, and returns the filtered carrier data.

    Authorization scopes required:
        - "active_inactive_carriers:carriers" or
        - "*:api"

    Args:
        request (CarriersEditRequestDTO): DTO containing filtering options like limit, offset, name, and count.
        db (Session): Database session dependency.
        _ : Security dependency ensuring the caller has appropriate scopes.

    Returns:
        JSON response with the list of carriers matching the filters or related metadata.
    """ 
    carrier_repo = CarrierRepository(db)
    carrier_service = CarrierService(db, carrier_repo)

    return await carrier_service.active_inactive_carriers(request)

@router.put("/{carrier_uid}/approval")
async def update_carrier_approval(
    carrier_uid: str = Path(...),
    approval_body: ApprovalBody = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["update:carrier_approval", "*:api"]))
):
    """
    Update the approval status of an carrier.

    This endpoint allows authorized users to approve or reject an carrier by updating
    its approval status in the system.

    Args:
        carrier_uid (str): The unique identifier of the carrier to be updated.
        approval_body (ApprovalBody): The payload containing the approval status (True or False).
        db (Session): SQLAlchemy session injected by dependency for database access.
        _ (Any): Dependency to ensure the required scopes are present.

    Returns:
        dict: A dictionary containing the carrier UID, the approval status, and the success flag.
    """
    carrier_repo = CarrierRepository(db)
    carrier_service = CarrierService(db=db, carrier_repo=carrier_repo)

    success = await carrier_service.update_carrier_approval(carrier_uid, approval_body.approved)
    return {"carrier_uid": carrier_uid, "approved": approval_body.approved, "success": success}
