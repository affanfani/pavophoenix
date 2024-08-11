from sqlalchemy.orm import Session

from app.models.address import Address
from app.schemas.address import AddressDTO

from app.utils.strings import generate_uid

class AddressService:
    
    def __init__(self, db: Session, address: AddressDTO = None):
        self.db = db
        self.address = address

    def create(self, address: AddressDTO = None) -> Address:

        if address is not None:
            self.address = address
        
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
    
    def has_changed(self, address: AddressDTO, existing_address: Address) -> bool:
        if address.address1 != existing_address.address1:
            return True
        if address.address2 != existing_address.address2:
            return True
        if address.city != existing_address.city:
            return True
        if address.state != existing_address.state:
            return True
        if address.zip != existing_address.zip:
            return True
        return False
    
    def to_dto(self, address: Address) -> AddressDTO:
        return AddressDTO(
            address1=address.address1,
            address2=address.address2,
            city=address.city,
            state=address.state,
            zip=address.zip
        )