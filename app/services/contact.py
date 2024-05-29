from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.schemas.contact import ContactDTO

from app.utils.strings import generate_uid

class ContactService:
    
    def __init__(self, db: Session, contact: ContactDTO = None):
        self.db = db
        self.contact = contact

    def create(self, contact_type_id) -> Contact:
        
        contact_uid = generate_uid("cont")
        
        contact_attributes = {
            "contact_uid": contact_uid,
            "contact_type_id": contact_type_id,
            "name": self.contact.name,
            "email": self.contact.email,
            "phone": self.contact.phone,
        }
        
        if self.contact.fax is not None:
            contact_attributes["fax"] = self.contact.fax
        
        contact = Contact(**contact_attributes)
        self.db.add(contact)
        
        return contact