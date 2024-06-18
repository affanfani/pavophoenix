from abc import ABC, abstractmethod
from pytest import Session

from app.models.provider.provider import Provider
from app.schemas.finance_application import QuoteDTO

class ProviderContract(ABC):

    def __init__(self, db: Session, provider: Provider = None):
        self.db = db
        self.provider = provider

    @abstractmethod
    async def create_quote(self) -> QuoteDTO:
        pass