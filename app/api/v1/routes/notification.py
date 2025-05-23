from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.notification import (SlackNotificationDTO)
from app.repository.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService


router = APIRouter()



@router.put("/slack", summary="Send Slack notification", tags=["Notification"])
async def send_slack_notification(
    payload: SlackNotificationDTO = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["update:carrier_approval", "*:api"]))
):
    """
    Sends a notification message to Slack for the specified entry type and name.
    """
    notification_repo = NotificationRepository(db)
    notification_service = NotificationService(db=db, notification_repo=notification_repo)

    try:
        success = await notification_service.send_slack_notification(payload.entry_type, payload.name)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"message": "Error sending Slack notification", "error": str(e)}
        )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Notification not sent. Possibly invalid entry type."}
        )

    return {"success": True, "message": "Notification sent successfully"}