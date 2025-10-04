from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.services.s3_uploads_service import S3UploadsService


router = APIRouter()


@router.get("/{application_uid}")
async def get_s3_uploads_by_applicationuid(
    application_uid: str,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application", "*:api"]))
):           
    s3_uploads_service = S3UploadsService(db)
    return await s3_uploads_service.get_s3_uploads_by_applicationuid(application_uid)
