import pytz

from datetime import datetime
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from app.models.insured import Insured
from app.models.address import Address
from app.models.contact import Contact

from app.schemas.insured import InsuredDTO, UpdateInsuredDTO

from app.services.address import AddressService
from app.services.contact import ContactService

from app.utils.constants import Constants
from app.utils.strings import generate_uid

class InsuredService:
    
    def __init__(self, db: Session, insured: InsuredDTO = None):
        self.db = db
        self.insured = insured

    def get(self, insured_uid: str) -> Insured:
        BusinessAddress = aliased(Address)
        MailingAddress = aliased(Address)
        RiskAddress = aliased(Address)
        InsuredContact = aliased(Contact)
        
        insured = self.db.query(Insured).join(
            BusinessAddress, Insured.business_address_uid == BusinessAddress.address_uid
        ).join(
            MailingAddress, Insured.mailing_address_uid == MailingAddress.address_uid
        ).join(
            RiskAddress, Insured.risk_address_uid == RiskAddress.address_uid
        ).join(
            InsuredContact, Insured.contact_uid == InsuredContact.contact_uid
        ).options(
            contains_eager(Insured.business_address, alias=BusinessAddress),
            contains_eager(Insured.mailing_address, alias=MailingAddress),
            contains_eager(Insured.risk_address, alias=RiskAddress),
            contains_eager(Insured.contact, alias=InsuredContact)
        ).filter(
            Insured.insured_uid == insured_uid
        ).first()

        return insured
    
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
    
    def update(self, insured_uid: str, data) -> Insured:
        """
        Updates the insured record in the database based on the provided insured UID.
        This method retrieves the insured record along with its related records (business address, 
        mailing address, risk address, and contact) and checks if any of these records need to be updated. 
        If changes are detected, the corresponding records are updated or created, and the insured record 
        is updated accordingly.
        Args:
            insured_uid (str): The unique identifier of the insured record to be updated.
        Returns:
            Insured: The updated insured record.
        """
        print(self.insured,"LLEGO AL UPDATE")
        insured_changed = False

        # Retrieve insured record with related records
        BusinessAddress = aliased(Address)
        MailingAddress = aliased(Address)
        RiskAddress = aliased(Address)
        InsuredContact = aliased(Contact)
        
        insured = self.db.query(Insured).join(
            BusinessAddress, Insured.business_address_uid == BusinessAddress.address_uid
        ).join(
            MailingAddress, Insured.mailing_address_uid == MailingAddress.address_uid
        ).join(
            RiskAddress, Insured.risk_address_uid == RiskAddress.address_uid
        ).join(
            InsuredContact, Insured.contact_uid == InsuredContact.contact_uid
        ).options(
            contains_eager(Insured.business_address, alias=BusinessAddress),
            contains_eager(Insured.mailing_address, alias=MailingAddress),
            contains_eager(Insured.risk_address, alias=RiskAddress),
            contains_eager(Insured.contact, alias=InsuredContact)
        ).filter(
            Insured.insured_uid == insured_uid
        ).first()

        if insured:
            address_service = AddressService(self.db)

            # Check if business address needs to be updated
            if address_service.has_changed(data.insured.addresses.business, insured.business_address):
                business_address = address_service.create(data.insured.addresses.business)
                insured.business_address_uid = business_address.address_uid
                insured_changed = True

            # Check if mailing address needs to be updated
            if data.insured.addresses.mailing is not None:
                if address_service.has_changed(data.insured.addresses.mailing, insured.mailing_address):
                    mailing_address = address_service.create(data.insured.addresses.mailing)
                    insured.mailing_address_uid = mailing_address.address_uid
                    insured_changed = True
            else:
                if insured.mailing_address_uid != insured.business_address_uid:
                    insured.mailing_address_uid = insured.business_address_uid
                    insured_changed = True

            # Check if risk address needs to be updated
            if not data.insured.addresses.risk_matches_business_address:
                if address_service.has_changed(data.insured.addresses.risk, insured.risk_address):
                    risk_address = address_service.create(data.insured.addresses.risk)
                    insured.risk_address_uid = risk_address.address_uid
                    insured_changed = True
            else:
                if insured.risk_address_uid != insured.business_address_uid:
                    insured.risk_address_uid = insured.business_address_uid
                    insured_changed = True

            # Check if contact needs to be updated
            if ContactService(self.db).has_changed(data.insured.contact, insured.contact):
                contact_service = ContactService(self.db, data.insured.contact)
                contact = contact_service.create(Constants.CONTACTTYPE_INSURED)
                insured.contact_uid = contact.contact_uid
                insured_changed = True
            
            if insured.name != data.insured.name:
                insured.name = data.insured.name
                insured_changed = True
            
            if insured.dba != data.insured.dba:
                insured.dba = data.insured.dba
                insured_changed = True

            if insured_changed:
                insured.updated_at = datetime.now(pytz.utc)            
                self.db.commit()
            print(insured,"INSURED") 
            return insured

    def to_dto(self, insured: Insured) -> InsuredDTO:
        insured_dto = InsuredDTO(
            insured_uid=insured.insured_uid,
            name=insured.name,
            dba=insured.dba,
            addresses={
                "business": AddressService(self.db).to_dto(insured.business_address),
                "mailing": AddressService(self.db).to_dto(insured.mailing_address),
                "risk": AddressService(self.db).to_dto(insured.risk_address)
            },
            contact=ContactService(self.db).to_dto(insured.contact)
        )
        
        return insured_dto
