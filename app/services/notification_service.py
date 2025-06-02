from sqlalchemy.orm import Session

from app.repository.notification_repository import NotificationRepository


class NotificationService:
    """
    Service class responsible for business logic related to notifications.

    This class coordinates higher-level operations such as triggering Slack 
    notifications through the repository layer.

    Attributes:
        db (Session): SQLAlchemy session used for database operations.
        notification_repo (NotificationRepository): Repository for handling notification persistence and actions.
    """

    def __init__(self, db: Session, notification_repo: NotificationRepository):
        """
        Initializes the NotificationService with the required database session and repository.

        Args:
            db (Session): SQLAlchemy database session.
            notification_repo (NotificationRepository): Instance of the notification repository.
        """
        self.db = db
        self.notification_repo = notification_repo

    async def send_slack_notification(self, entry_type: str, name: str) -> bool:
        """
        Sends a Slack notification for a specific entry type and name.

        Returns True if sent successfully. Otherwise raises HTTPException.
        """
        return self.notification_repo.send_slack_notification(entry_type, name)
    
    async def send_email_notification(self, entry_type: str, name: str) -> bool:
        """
        Sends a Email notification for a specific entry type and name.

        Returns True if sent successfully. Otherwise raises HTTPException.
        """
        return self.notification_repo.send_email_notification(entry_type, name)
