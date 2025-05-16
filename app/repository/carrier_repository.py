from sqlalchemy.orm import Session
from ..models.carrier import Carrier
from datetime import datetime
import pytz
from typing import Optional
from sqlalchemy import update


class CarrierRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, carrier_uid: str) -> Carrier:
        return self.db.query(Carrier).filter(Carrier.carrier_uid == carrier_uid).first()

    async def update_approved(self, carrier_uid: str, approved: int) -> Optional[Carrier]:
        stmt = (
            update(Carrier)
            .where(Carrier.carrier_uid == carrier_uid)
            .values(approved=approved)
        )
        await self.db.execute(stmt)
        await self.db.commit()

        # Si necesitas devolver el carrier actualizado, haz un SELECT aparte:
        updated_carrier = await self.db.get(Carrier, carrier_uid)
        return updated_carrier
