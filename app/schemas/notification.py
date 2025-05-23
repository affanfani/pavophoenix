from pydantic import BaseModel, Field

class SlackNotificationDTO(BaseModel):
    """
    Data Transfer Object for Slack notification payload.

    Attributes:
        entry_type (str): Type of the entry triggering the notification.
                          Allowed values: "carrier", "wholesaler".
        name (str): Name associated with the entry.
    """
    entry_type: str = Field(..., pattern="^(carrier|wholesaler)$")
    name: str