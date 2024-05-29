from sqlalchemy.orm import Session

from app.models.address import Address
from app.schemas.address import AddressDTO

from app.utils.strings import generate_uid

class AddressService:
    
    def __init__(self, db: Session, address: AddressDTO = None):
        self.db = db
        self.address = address

    def create(self) -> Address:
        
        address_uid = generate_uid("addr")
        address_attributes = {
            "address_uid": address_uid,
            "address1": self.address.address1,
            "city": self.address.city,
            "state": self.address.state,
            "zip": self.address.zip,
        }
        if self.address.address2 is not None:
            address_attributes["address2"] = self.address.address2
        
        address = Address(**address_attributes)
        self.db.add(address)
        
        return address