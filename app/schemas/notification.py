from pydantic import BaseModel
from typing import Literal

class SlackNotificationDTO(BaseModel):
    """
    Data Transfer Object for Slack notification payload.

    Attributes:
        entry_type (str): Type of the entry triggering the notification.
                          Allowed values: "carrier", "wholesaler".
        name (str): Name associated with the entry.
    """
    entry_type: Literal["carrier", "wholesaler"]
    name: str
    
class EmailNotificationDTO(BaseModel):
    """
    Data Transfer Object for Email notification payload.

    Attributes:
        entry_type (str): Type of the entry triggering the notification.
                          Allowed values: "carrier", "wholesaler".
        name (str): Name associated with the entry.
    """
    entry_type: Literal["carrier", "wholesaler"]
    name: str