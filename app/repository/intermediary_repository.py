from sqlalchemy.orm import Session
from ..models.intermediary import Intermediary
from datetime import datetime
import pytz
from typing import Optional
from sqlalchemy import update


class IntermediaryRepository:
    def __init__(self, db: Session):
        self.db = db  

    def update_approved(self, intermediary_uid: str, approved: int) -> Optional[Intermediary]:
        stmt = (
            update(Intermediary)
            .where(Intermediary.intermediary_uid == intermediary_uid)
            .values(approved=approved)
        )
        self.db.execute(stmt)
        self.db.commit()
        
        updated_intermediary = self.db.get(Intermediary, intermediary_uid)
        return updated_intermediary
