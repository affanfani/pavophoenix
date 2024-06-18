from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from app.models.insured import Insured
from app.models.address import Address

from app.schemas.insured import InsuredDTO

from app.services.address import AddressService
from app.services.contact import ContactService

from app.utils.constants import Constants
from app.utils.strings import generate_uid

class InsuredService:
    
    def __init__(self, db: Session, insured: InsuredDTO = None):
        self.db = db
        self.insured = insured

    def create(self) -> Insured:
        
        # check if insured already exists
        BusinessAddress = aliased(Address)
        insured_exists = self.db.query(Insured).join(
            BusinessAddress, Insured.business_address_uid == BusinessAddress.address_uid
        ).options(
            contains_eager(Insured.business_address, alias=BusinessAddress)
        ).filter(
            or_(
                and_(
                    Insured.name == self.insured.name,
                    BusinessAddress.state == self.insured.addresses.business.state,
                    BusinessAddress.zip == self.insured.addresses.business.zip
                ),
                and_(
                    BusinessAddress.address1 == self.insured.addresses.business.address1,
                    BusinessAddress.state == self.insured.addresses.business.state,
                    BusinessAddress.zip == self.insured.addresses.business.zip
                )
            )
        ).first()

        if insured_exists:
            return insured_exists
        else:    
            # Create new business address
            address_service = AddressService(self.db, self.insured.addresses.business)
            business_address = address_service.create()
            business_address_uid = business_address.address_uid

            # Create new mailing address if provided, else use business address
            if self.insured.addresses.mailing is not None:
                address_service = AddressService(self.db, self.insured.addresses.mailing)
                mailing_address = address_service.create()
                mailing_address_uid = mailing_address.address_uid
            else:
                mailing_address_uid = business_address_uid

            # Create new risk address if provided, else use business address
            if self.insured.addresses.risk_matches_business_address:
                risk_address_uid = business_address_uid
            else:
                address_service = AddressService(self.db, self.insured.addresses.risk)
                risk_address = address_service.create()
                risk_address_uid = risk_address.address_uid

            # Create new contact
            contact_service = ContactService(self.db, self.insured.contact)
            contact = contact_service.create(Constants.CONTACTTYPE_INSURED)
            contact_uid = contact.contact_uid 
            
            insured_uid = generate_uid("ins")
            
            insured_attributes = {
                "insured_uid": insured_uid,
                "name": self.insured.name,
                "business_address_uid": business_address_uid,
                "mailing_address_uid": mailing_address_uid,
                "risk_address_uid": risk_address_uid,
                "contact_uid": contact_uid
            }

            if self.insured.dba is not None:
                insured_attributes["dba"] = self.insured.dba
            
            insured = Insured(**insured_attributes)
            self.db.add(insured)
            
            return insured