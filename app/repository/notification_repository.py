from datetime import datetime
from typing import Optional
import pytz

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.utils.slack import Slack
from app.constants.constants import (SLACK_MESSAGES)

class NotificationRepository:
    
    slack_util = Slack()
    
    def __init__(self, db: Session):
        self.db = db

    def send_slack_notification(self, entry_type: str, name: str) -> bool:
       
        try:
            message_template = SLACK_MESSAGES.get(entry_type)
            if not message_template:
                raise ValueError(f"Invalid entry type '{entry_type}'")

            message = message_template.format(name=name)
            self.slack_util.send_message(message, SLACK_CHANNEL_NEW_ENTRIES)
            
            return True
            
        except Exception as e:
            raise InternalException("The notification could not be sent via Slack.") from e         
        