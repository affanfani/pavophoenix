from sqlalchemy.orm import Session
from ..models.carrier import Carrier

class CarrierRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, carrier_id: int) -> Carrier:
        return self.db.query(Carrier).filter(Carrier.id == carrier_id).first()

    def update_approved(self, carrier_id: int, approved: bool) -> Carrier:
        carrier = self.get_by_id(carrier_id)
        if carrier:
            carrier.approved = approved
            self.db.commit()
            self.db.refresh(carrier)
        return carrier
