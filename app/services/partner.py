import json
from app.db.database import SessionLocal

from app.models.partner import Partner
from app.schemas.partner import PartnerRequestDTO, PartnerResponseDTO

from app.utils.strings import generate_uid, generate_client_secret, hash_string
from app.utils.exceptions import InternalException, ExistsException

class PartnerService:
    
    def __init__(self, partner: PartnerRequestDTO = None):
        # Initialize the service with database session
        self.db_session = SessionLocal()
        self.partner = partner

    def create(self) -> PartnerResponseDTO:
        
        # Check if partner with the same name already exists
        partner_exists = self.db_session.query(Partner).filter(Partner.name == self.partner.name).first()
        if partner_exists:
            details = PartnerResponseDTO(
                partner_uid=partner_exists.partner_uid,
                name=partner_exists.name,
                short_name=partner_exists.short_name,
                message="Partner already exists."
            )
            raise ExistsException(details.dict())
        
        # Create new partner_uid
        partner_uid = generate_uid("part")

        # Create new random secret and have it hashed before saving
        client_secret = generate_client_secret()
        client_secret_hashed = hash_string(client_secret)

        new_partner = Partner(
            partner_uid=partner_uid,
            name=self.partner.name,
            short_name=self.partner.short_name,
            client_secret=client_secret_hashed,
            allowed_scopes=self.partner.allowed_scopes
        )
        
        self.db_session.add(new_partner)

        try:
            self.db_session.commit()
            print(f"Partner '{self.partner.name}' created successfully.")
        except Exception as e:
            self.db_session.rollback()
            print(f"Error creating partner '{self.partner.name}': {e}")
            raise InternalException()
        finally:
            self.db_session.close()
        
        return PartnerResponseDTO(
            partner_uid=partner_uid,
            name=self.partner.name,
            short_name=self.partner.short_name,
            client_secret=client_secret,
            allowed_scopes=self.partner.allowed_scopes
        )