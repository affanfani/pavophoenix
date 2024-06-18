import os
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_

from sqlalchemy.orm import Session

from app.models.application.quote import Quote

from app.models.provider.provider import Provider
from app.schemas.finance_application import QuoteDTO, FinanceApplicationDTO

from app.services.providers.financepro import FinanceProService

from app.utils.constants import Constants
from app.utils.exceptions import InternalException
from app.utils.strings import generate_uid
from app.utils.slack import Slack

class ProviderService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        self.db = db
        if not provider:
            slack_message = f"Provider cannot be None when initializing ProviderService"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None
        self.provider = provider
        self.provider_service = self.initialize_provider_service() if provider else None

    def initialize_provider_service(self):
        
        # FINANCE PRO
        # ================================================
        if self.provider.provider_uid == Constants.PROVIDER_STETSON \
        or self.provider.provider_uid == Constants.PROVIDER_AGILE \
        or self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
            
            print("--------------------------------------------------")
            print("Provider: FinancePro")
            return FinanceProService(self.db, self.provider)
        
        # GO2
        # ================================================
    
    async def create_quote(self, finance_application: FinanceApplicationDTO = None) -> QuoteDTO:
        
        print("--------------------------------------------------")
        print(f"ProviderService - Create Quote")
        if not finance_application:
            slack_message = f"Create Quote for provider {self.provider.short_name}: No Finance Application passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.create_quote(finance_application)
        
        return response
    
    async def refresh_quote(self, quote_id: str = None) -> QuoteDTO:
        print("--------------------------------------------------")
        print(f"ProviderService - Refresh Quote")
        if not quote_id:
            slack_message = f"Refresh Quote: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.refresh_quote(quote_id)
        print("--------------------------------------------------")
        print("Response:")
        print(response)

        return response

    async def get_finance_agreement(self, quote_id: str = None) -> str:
        
        print("--------------------------------------------------")
        print(f"ProviderService - Get Finance Agreement")
        if not quote_id:
            slack_message = f"Get Finance Agreement: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.get_finance_agreement(quote_id)

        return response