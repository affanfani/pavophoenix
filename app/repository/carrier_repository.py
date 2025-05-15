from sqlalchemy.orm import Session
from ..models.carrier import Carrier
from datetime import datetime
import pytz

class CarrierRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, carrier_uid: str) -> Carrier:
        return self.db.query(Carrier).filter(Carrier.carrier_uid == carrier_uid).first()

    def update_approved(self, carrier_uid: str, approved: bool) -> Carrier:
        carrier = self.get_by_id(carrier_uid)
        if carrier:
            carrier.approved = approved
            carrier.updated_at = datetime.now(pytz.utc)  # Si estás manejando timestamps, es útil actualizar esto
            self.db.commit()
            self.db.refresh(carrier)
        return carrier
