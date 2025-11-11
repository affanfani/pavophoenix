from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_
from fastapi.encoders import jsonable_encoder

from app.db.database import session_scope
from sqlalchemy.orm import Session

from app.models.agency import Agency
from app.models.address import Address

from app.models.provider.provider_blacklist import ProviderBlacklist
from app.services.contact import ContactService
from app.services.address import AddressService
from app.repository.agency_repository import AgencyRepository
from app.repository.addresses_repository import AddressesRepository
from app.schemas.agency import AgencyRequestDTO, AgencyResponseDTO, UpdateAgencyDetailsDTO

from app.utils.constants import Constants
from app.utils.strings import generate_uid
from app.utils.exceptions import ExistsException
from app.constants import constants
from app.core.log import logger


class AgencyService:
    
    def __init__(self, db: Session, agency: AgencyRequestDTO = None):
        self.db = db
        self.agency = agency
        self.agency_repo = AgencyRepository(db)
        self.addresses_repo = AddressesRepository(db)

    def create(self) -> AgencyResponseDTO:
        """
        Creates a new agency in the database.

        Args:
            None.

        Returns:
            AgencyResponseDTO: A data transfer object containing the details of the newly created agency.

        Raises:
            None.
        """

        # Check if agency already exists
        # Condition 1: We have the same name in the same business state and zipcode
        # Condition 2: We have the same address1 in the same business state and zipcode
        BusinessAddress = aliased(Address)
        agency_exists = self.db.query(Agency).join(
            BusinessAddress, Agency.business_address_uid == BusinessAddress.address_uid
        ).options(
            contains_eager(Agency.business_address, alias=BusinessAddress)
        ).filter(
            or_(
                and_(
                    Agency.name == self.agency.name,
                    BusinessAddress.state == self.agency.addresses.business.state,
                    BusinessAddress.zip == self.agency.addresses.business.zip
                ),
                and_(
                    BusinessAddress.address1 == self.agency.addresses.business.address1,
                    BusinessAddress.state == self.agency.addresses.business.state,
                    BusinessAddress.zip == self.agency.addresses.business.zip
                )
            )
        ).first()

        if agency_exists:
            raise ExistsException("Agency already exists")
        
        # Create new contact
        contact_service = ContactService(self.db, self.agency.contact)
        new_contact = contact_service.create(Constants.CONTACTTYPE_AGENCY)
        contact_uid = new_contact.contact_uid

        # Create new business address
        address_service = AddressService(self.db, self.agency.addresses.business)
        business_address = address_service.create()
        business_address_uid = business_address.address_uid

        # Create new mailing address if provided, else use business address
        if self.agency.addresses.mailing is not None:
            address_service = AddressService(self.db, self.agency.addresses.mailing)
            mailing_address = address_service.create()
            mailing_address_uid = mailing_address.address_uid
        else:
            mailing_address_uid = business_address_uid
        
        # Create new agency
        agency_uid = generate_uid("agcy")
        self.agency_uid = agency_uid
        
        new_agency = Agency(
            agency_uid=agency_uid,
            name=self.agency.name,
            contact_uid=contact_uid,
            mailing_address_uid=mailing_address_uid,
            business_address_uid=business_address_uid
        )
        
        self.db.add(new_agency)

        # Add new agency to blacklist of Providers
        self.add_to_blacklist()
        
        return AgencyResponseDTO(
            agency_uid=agency_uid,
            name=self.agency.name,
            addresses=self.agency.addresses,
            contact=self.agency.contact,
            referral=self.agency.referral
        ).dict()
    
    def add_to_blacklist(self) -> bool:
        """
        Adds the agency to the blacklist of provider Stetson
        """
        
        blacklist_agency = ProviderBlacklist(
            provider_uid="prov_2NhNBJHqi9JVYBQirwpTFc0iTNw",
            record_uid=self.agency_uid,
            base_table="agency"
        )

        self.db.add(blacklist_agency)

        return True
    
    def can_finance_broker_fee(self, agency_uid) -> bool:
        """
        Checks if the agency can finance broker fees.
        """
        agency = self.db.query(Agency).filter(Agency.agency_uid == agency_uid).first()
        
        return agency.can_finance_broker_fee if self.agency else False
    
    
    async def update_agency_details(self, agency_uid: str, request: UpdateAgencyDetailsDTO):
        """
        Updates the details of an existing agency and its related address record.

        This method performs two coordinated updates:
        1. Updates the agency’s basic information (e.g., name) in the main agency repository.
        2. Updates the agency’s mailing address information in the address repository.

        Args:
            agency_uid (str): The unique identifier (UID) of the agency to be updated.
            request (UpdateAgencyDetailsDTO): The data transfer object containing the
                updated agency and address details.

        Returns:
            dict: A JSON-serializable dictionary containing the updated agency details.

        Raises:
            ValueError: If no agency is found with the given UID.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_AGENCY_SERVICE,
            extra={
                "agency_uid": agency_uid,
                "request_data": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
               
        updated_agency = await self.agency_repo.update_agency_details(agency_uid, request.name)
        
        if not updated_agency:
            raise ValueError(f"Agency with UID {agency_uid} not found")
        
        data = {
            "address1": request.address,
            "city": request.city,
            "state": request.state,
            "zip": request.zip
        }
        
        await self.addresses_repo.update_agency_details(updated_agency["mailing_address_uid"], data)

        return jsonable_encoder(updated_agency)