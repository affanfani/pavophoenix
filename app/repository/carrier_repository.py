from datetime import datetime
from typing import Optional

import pytz
from sqlalchemy import update
from sqlalchemy.orm import Session

from ..models.carrier import Carrier


class CarrierRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, carrier_uid: str) -> Carrier:
        return self.db.query(Carrier).filter(Carrier.carrier_uid == carrier_uid).first()

    def update_approved(self, carrier_uid: str, approved: int) -> Optional[Carrier]:
        """
        Update the approval status of an carrier in the database.

        This method updates the `approved` field for the carrier with the given UID
        and returns the updated carrier instance.

        Args:
            carrier_uid (str): The unique identifier of the carrier.
            approved (int): The new approval status (typically 0 or 1).

        Returns:
            Optional[Carrier]: The updated carrier object if found, otherwise None.
        """
        stmt = (
            update(Carrier)
            .where(Carrier.carrier_uid == carrier_uid)
            .values(
                approved=approved,
                updated_at=datetime.utcnow()
            )
        )
        self.db.execute(stmt)
        self.db.commit()
        
        updated_carrier = self.db.get(Carrier, carrier_uid)
        return updated_carrier
