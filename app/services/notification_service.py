from typing import List

from sqlalchemy import func, case
from sqlalchemy.future import select
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session, selectinload

from app.schemas.notification import SlackNotificationDTO
from ..repository.notification_repository import NotificationRepository


class NotificationService:

    def __init__(self, db: Session, notification_repo: NotificationRepository):

        self.db = db
        self.notification_repo = notification_repo

    async def send_slack_notification(self, entry_type: str, name: str) -> bool:
        
        return self.notification_repo.send_slack_notification(entry_type, name)
    