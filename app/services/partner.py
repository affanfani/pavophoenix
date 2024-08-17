from app.db.database import session_scope_context

from app.models.partner import Partner
from app.models.oauth.scope_level import ScopeLevel
from app.schemas.partner import PartnerRequestDTO, PartnerResponseDTO

from app.utils.strings import generate_uid, generate_client_secret, hash_string
from app.utils.exceptions import InternalException, ExistsException

class PartnerService:
    
    def __init__(self, partner: PartnerRequestDTO = None):
        # Initialize the service with database session
        self.partner = partner

    def create(self) -> PartnerResponseDTO:
        
        with session_scope_context() as db_session:
        # Check if partner with the same name already exists
            partner_exists = db_session.query(Partner).filter(Partner.name == self.partner.name).first()

        if partner_exists:
            raise ExistsException("Partner already exists")
            
        with session_scope_context() as db_session:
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
                scope_level_id=self.partner.scope_level
            )
            
            db_session.add(new_partner)
        
        return PartnerResponseDTO(
            partner_uid=partner_uid,
            name=self.partner.name,
            short_name=self.partner.short_name,
            client_secret=client_secret,
            scope_level=self.partner.scope_level
        )