from app.db.database import session_scope
from sqlalchemy.orm import Session

from app.models.provider.provider import Provider
from app.schemas.provider.provider import ProviderRequestDTO, ProviderResponseDTO

from app.utils.strings import generate_uid
from app.utils.exceptions import ExistsException

class ProviderService:
    
    def __init__(self, db: Session, provider: ProviderRequestDTO = None):
        # Initialize the service with database session
        self.db = db
        self.provider = provider

    def create(self) -> ProviderResponseDTO:
        
        # Check if provider with the same name already exists
        provider_exists = self.db.query(Provider).filter(Provider.name == self.provider.name).first()

        if provider_exists:
            raise ExistsException("Provider already exists")
            
        # Create new provider
        provider_uid = generate_uid("prov")

        new_provider = Provider(
            provider_uid=provider_uid,
            name=self.provider.name,
            short_name=self.provider.short_name,
            accepts_new_quotes=True,
            active=True
        )
        
        self.db.add(new_provider)
        
        return ProviderResponseDTO(
            provider_uid=provider_uid,
            name=self.provider.name,
            short_name=self.provider.short_name,
        )