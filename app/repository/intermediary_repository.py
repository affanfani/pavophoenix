from datetime import datetime
from typing import Optional

import pytz
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..models.intermediary import Intermediary


class IntermediaryRepository:
    def __init__(self, db: Session):
        self.db = db  

    def update_approved(self, intermediary_uid: str, approved: int) -> Optional[Intermediary]:
        """
        Update the approval status of an intermediary in the database.

        This method updates the `approved` field for the intermediary with the given UID
        and returns the updated intermediary instance.

        Args:
            intermediary_uid (str): The unique identifier of the intermediary.
            approved (int): The new approval status (typically 0 or 1).

        Returns:
            Optional[Intermediary]: The updated intermediary object if found, otherwise None.
        """
        stmt = (
            update(Intermediary)
            .where(Intermediary.intermediary_uid == intermediary_uid)
            .values(
                approved=approved,
                updated_at=datetime.utcnow()
            )
        )
        self.db.execute(stmt)
        self.db.commit()
        
        updated_intermediary = self.db.get(Intermediary, intermediary_uid)
        return updated_intermediary
