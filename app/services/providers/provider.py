import os
import decimal
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_

from sqlalchemy.orm import Session

from app.models.provider.provider import Provider
from app.schemas.finance_application import QuoteDTO, FinanceApplicationDTO

from app.services.providers.easy2quote import Easy2QuoteService
from app.services.providers.financepro import FinanceProService
from app.services.providers.firstlink import FirstLinkService
from app.services.providers.pbs import PBSService
from app.utils.constants import Constants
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
        print(f"ProviderService initialized for {self.provider.short_name}")

    def initialize_provider_service(self):
        
        # EASY2QUOTE
        # ================================================
        #if self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
            
        #    return Easy2QuoteService(self.db, self.provider)
        
        # FINANCE PRO
        # ================================================
        if self.provider.provider_uid == Constants.PROVIDER_STETSON \
        or self.provider.provider_uid == Constants.PROVIDER_AGILE \
        or self.provider.provider_uid == Constants.PROVIDER_SIUPREM \
        or self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
            
            return FinanceProService(self.db, self.provider)
        
        # GO2
        # ================================================
        if self.provider.provider_uid == Constants.PROVIDER_INPUT1:
            return PBSService(self.db, self.provider)
        
        # FIRST Insurance Funding
        # ================================================
        if self.provider.provider_uid == Constants.PROVIDER_FIRSTLINK:
            return FirstLinkService(self.db, self.provider)
        
    
    async def create_quote(self, finance_application: FinanceApplicationDTO = None, endorsement_uid=None):
        
        print(f"ProviderService.create_quote: {self.provider.short_name}")
        
        if not finance_application:
            slack_message = f"Create Quote for provider {self.provider.short_name}: No Finance Application passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False

        response = await self.provider_service.create_quote(finance_application, endorsement_uid)
        
        return response
    
    async def refresh_quote(self, quote_id: str = None):
        
        if not quote_id:
            slack_message = f"Refresh Quote: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.refresh_quote(quote_id)
        return response

    async def get_finance_agreement(self, quote_id: str = None) -> str:
        
        if not quote_id:
            slack_message = f"Get Finance Agreement: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.get_finance_agreement(quote_id)

        return response
    
    async def get_payment_url(self, finance_application: FinanceApplicationDTO, quote_id: str = None) -> str:
        
        print(f"Get Payment URL provider for {self.provider.short_name}")
        if not quote_id:
            slack_message = f"Get Payment URL: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.get_payment_url(finance_application, quote_id)

        print(f"Payment URL: {response}")

        return response

    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0, dp_collected: bool = False):
        if not quote_id:
            slack_message = f"Refresh Quote: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.process_quote(quote_id, dp_amount)

        return response

    async def get_account_details(self, account_number: str = None):
        
        response = await self.provider_service.get_account_details(account_number)

        return response
    
    async def get_quote_details(self, quote_number: str = None):
        
        response = await self.provider_service.get_quote_details(quote_number)

        return response