from fastapi import APIRouter, Depends, Response, status 
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.application import ApplicationRequestDTO, ApplicationListRequestDTO, PatchApplicationStatusDTO
from app.services.application import ApplicationService


router = APIRouter()

@router.get("{application_uid}/")
@router.get("/{application_uid}/")
async def get_application(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application", "*:api"]))
):
    application_service = ApplicationService(db)
    
    return await application_service.get(application_uid)

@router.post("")
@router.post("/")
async def post_application(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application", "*:api"]))
):
    application_service = ApplicationService(db, application)
    
    return await application_service.create()

@router.patch("")
@router.patch("/")
async def patch_application(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application", "*:api"]))
):
    application_service = ApplicationService(db, application)
    
    return await application_service.update()

@router.patch("status/")
@router.patch("/status/")
async def patch_application(
    status_data: PatchApplicationStatusDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application", "patch:application_status", "*:api"]))
):
    application_service = ApplicationService(db)
    
    await application_service.update_status(status_data.uid, status_data.status)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.get("/list")
@router.get("/list/")
async def list_applications(
    request: ApplicationListRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["list:applications", "*:api"]))
):
    application_service = ApplicationService(db)
    
    return await application_service.list(request.agency_uid)

@router.post("{application_uid}/sendquotes/")
@router.post("/{application_uid}/sendquotes/")
async def post_application(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:send_quotes", "*:api"]))
):
    application_service = ApplicationService(db)
    
    await application_service.send_quotes(application_uid)

    return Response(status_code=status.HTTP_204_NO_CONTENT)
