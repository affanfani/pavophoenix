from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.notification import (SlackNotificationDTO, EmailNotificationDTO)
from app.repository.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService
from app.core.log import logger


router = APIRouter()


@router.post("/slack", summary="Send Slack notification", tags=["notification"])
async def send_slack_notification(
    payload: SlackNotificationDTO = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["send:send_slack_notification", "*:api"]))
):
    """
    Sends a notification message to Slack for the specified entry type and name.
    """
    logger.info("Received Slack notification payload", extra={"payload": payload.model_dump()})
    
    notification_repo = NotificationRepository(db)
    notification_service = NotificationService(db=db, notification_repo=notification_repo)

    success = await notification_service.send_slack_notification(payload.entry_type, payload.name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Notification not sent. Possibly invalid entry type."}
        )

    return {"success": True, "message": "Notification sent successfully"}

@router.post("/email", summary="Send Email notification", tags=["notification"])
async def send_semail_notification(
    payload: EmailNotificationDTO = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["send:send_email_notification", "*:api"]))
):
    """
    Sends a notification message to Email for the specified entry type and name.
    """
    logger.info("Received Email notification payload", extra={"payload": payload.model_dump()})
    
    notification_repo = NotificationRepository(db)
    notification_service = NotificationService(db=db, notification_repo=notification_repo)

    success = await notification_service.send_email_notification(payload.entry_type, payload.name)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Notification not sent. Possibly invalid entry type."}
        )

    return {"success": True, "message": "Notification sent successfully"}