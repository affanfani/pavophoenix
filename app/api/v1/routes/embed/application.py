from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.core.middleware.oauth import OAuthMiddleware
from app.services.application import ApplicationService


router = APIRouter()
oauth_middleware = OAuthMiddleware()

@router.get("/{application_uid}")
@router.get("/{application_uid}/")
async def get_application_embed(
    application_uid: str,
    token_data: dict = Depends(oauth_middleware),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application","access:embed"]))
):
    partner_uid = (token_data["partner_uid"])

    application_service = ApplicationService(db)
    
    return await application_service.get_with_partner(application_uid, partner_uid)