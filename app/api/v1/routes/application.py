from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope

from app.schemas.application import ApplicationRequestDTO
from app.services.application import ApplicationService


router = APIRouter()

@router.post("")
@router.post("/")
async def post_application(
    application: ApplicationRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application", "*:api"]))
):
    application_service = ApplicationService(db, application)
    
    return await application_service.create()