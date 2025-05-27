import os
from fastapi import HTTPException
from typing import Optional
import pytz

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.utils.slack import Slack
from app.utils.email import EmailQueue
from app.constants.constants import SLACK_MESSAGES, EMAIL_RECIPIENT, EMAIL_SUBJECT
from app.core.log import logger
from app.templates.email_carrier_notification import email_carrier_template
from app.templates.email_wholesaler_notification import email_wholesaler_template


class NotificationRepository:
    """
    Repository class for handling notification-related operations.

    This class provides methods to manage notifications, such as sending 
    formatted messages to a Slack channel based on business rules.

    Attributes:
        slack_util (Slack): Utility instance used to interface with the Slack API.
        db (Session): SQLAlchemy database session used for database operations.
    """
        
    slack_util = Slack()
    email_util = EmailQueue()
    
    email_templates = {
        "carrier": email_carrier_template,
        "wholesaler": email_wholesaler_template,
    }  
    
    def __init__(self, db: Session):
        """
        Initializes the NotificationRepository with a database session.

        Args:
            db (Session): SQLAlchemy session for database interactions.
        """
        
        self.db = db        
        self.slack_channel = os.getenv("SLACK_CHANNEL_NEW_ENTRIES")
        if not self.slack_channel:
            logger.warning("SLACK_CHANNEL_NEW_ENTRIES is not set in environment variables.")
        
    def send_slack_notification(self, entry_type: str, name: str) -> bool:
        """
        Sends a Slack notification using a message template based on the entry type.

        Args:
            entry_type (str): The type of entry that triggers the notification. 
                            Expected values: "carrier", "wholesaler".
            name (str): The name to be included in the Slack message.

        Returns:
            bool: True if the message was successfully sent to Slack.

        Raises:
            HTTPException: 
                - 400 if the entry_type is invalid.
                - 500 if the Slack message sending fails due to an unexpected error.
        """
        try:
            message_template = SLACK_MESSAGES.get(entry_type)
            
            if not message_template:                
                raise HTTPException(status_code=400, detail=f"Invalid entry type '{entry_type}'")

            message = message_template.format(name=name)            
            self.slack_util.send_message(message, self.slack_channel)            
            
            return True
        
        except HTTPException as e:
            logger.warning("Known error while sending Slack notification", extra={"error": str(e)})
            raise
        
        except Exception as e:            
            raise HTTPException(status_code=500, detail="Slack notification failed.")
        
    def send_email_notification(self, entry_type: str, name: str) -> bool:
        """
        Sends a Email notification using a message template based on the entry type.

        Args:
            entry_type (str): The type of entry that triggers the notification. 
                            Expected values: "carrier", "wholesaler".
            name (str): The name to be included in the Email message.

        Returns:
            bool: True if the message was successfully sent to Email.

        Raises:
            HTTPException: 
                - 400 if the entry_type is invalid.
                - 500 if the Email message sending fails due to an unexpected error.
        """
        try:
            template = self.email_templates.get(entry_type)
            
            if not template:
                raise HTTPException(status_code=400, detail=f"Invalid entry type '{entry_type}'")
            
            message = template.format(name=name)
            
            response = self.email_util.send_message(
                recipient=EMAIL_RECIPIENT,
                subject=EMAIL_SUBJECT,
                body=message
            )

            if not response:
                logger.error("Email sending failed for entry_type '%s'", entry_type)
                raise HTTPException(status_code=500, detail="Failed to send email notification")  
                            
            return True
        
        except HTTPException as e:
            logger.warning("Known error while sending email", extra={"error": str(e)})
            raise
        
        except Exception as e:            
            raise HTTPException(status_code=500, detail="Email notification failed.")
            