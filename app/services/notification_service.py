from sqlalchemy.orm import Session

from app.repository.notification_repository import NotificationRepository


class NotificationService:

    def __init__(self, db: Session, notification_repo: NotificationRepository):

        self.db = db
        self.notification_repo = notification_repo

    async def send_slack_notification(self, entry_type: str, name: str) -> bool:
        """
        Sends a Slack notification for a specific entry type and name.
        
        Args:
            entry_type (str): The type of entry (e.g., 'carrier', 'wholesaler').
            name (str): The name associated with the entry.
        
        Returns:
            bool: True if the notification was sent successfully, False otherwise.
        
        Raises:
            Exception: If the notification fails due to internal error.
        """
        try:
            self.notification_repo.send_slack_notification(entry_type, name)
            return True
        except Exception as e:
            raise e