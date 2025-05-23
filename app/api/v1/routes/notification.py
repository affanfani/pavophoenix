from fastapi import APIRouter, Body, Path, Depends
from sqlalchemy.orm import Session

from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.notification import (SlackNotificationDTO)


router = APIRouter()

@router.put("/slack")
async def send_slack_notification(
    request_body: SlackNotificationDTO = Body(...),
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["update:carrier_approval", "*:api"]))
):
    """
    Update the approval status of an carrier.

    This endpoint allows authorized users to approve or reject an carrier by updating
    its approval status in the system.

    Args:
        request_body (SlackNotificationDTO): The payload containing the data.
        db (Session): SQLAlchemy session injected by dependency for database access.
        _ (Any): Dependency to ensure the required scopes are present.

    Returns:
        dict: A dictionary containing the entry_type(carrier or wholesaler) and name, and the success flag.
    """
    notification_repo = NotificationRepository(db)
    notification_service = NotificationService(db=db, notification_repo=notification_repo)

    success = await notification_service.send_slack_notification(request_body.entry_type, request_body.name)
    return {"success": success}