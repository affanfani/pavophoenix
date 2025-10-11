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

from app.core.log import logger


class ProviderService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        self.db = db
        self.provider = provider
        self.provider_service = None
        
        if not provider:
            self._notify_error("Provider cannot be None when initializing ProviderService")
            return
               
        
        self.provider_service = self.initialize_provider_service()

        if not self.provider_service:
            self._notify_error(f"No matching provider service found for UID: {provider.provider_uid}")
        else:
            logger.info("ProviderService initialized", extra={"provider_short_name": self.provider.short_name})


    def _notify_error(self, message: str):
        logger.error(message)
        self.slack_util.send_message(message, os.environ.get("SLACK_ERROR_CHANNEL"))


    def initialize_provider_service(self):
        """
        Initializes the appropriate provider service based on the provider's UID.

        Args:
            None

        Returns:
            ProviderService: An instance of the appropriate provider service class.

        Raises:
            None
        """
        uid = self.provider.provider_uid
        # EASY2QUOTE
        # ================================================
        #if self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
            
        #    return Easy2QuoteService(self.db, self.provider)
        
        # FINANCE PRO
        # ================================================
        if uid in [Constants.PROVIDER_STETSON, Constants.PROVIDER_AGILE,
                   Constants.PROVIDER_SIUPREM, Constants.PROVIDER_CAPITAL]:
            return FinanceProService(self.db, self.provider)
                
        # GO2
        # ================================================
        if uid == Constants.PROVIDER_INPUT1:
            return PBSService(self.db, self.provider)
        
        # FIRST Insurance Funding
        # ================================================
        if uid == Constants.PROVIDER_FIRSTLINK:
            return FirstLinkService(self.db, self.provider)
        
        return None
    
        
    async def create_quote(self, finance_application: FinanceApplicationDTO = None, endorsement_uid=None,down_payment_perc: int = 15,monthly_installments: int = 9):
        """
        Creates a quote for the given finance application using the provider service.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to create a quote.
            endorsement_uid (str, optional): The UID of the endorsement if applicable.

        Returns:
            ProviderService: An instance of the appropriate provider service class.

        Raises:
            None
        """

        if not finance_application:
            self._notify_error(f"Create Quote failed for provider {self.provider.short_name}: No Finance Application provided")
            return None

        if not self.provider_service:
            self._notify_error(f"Cannot create quote: provider_service is None for {self.provider.short_name}")
            return None

        try:
            if self.provider.short_name == "FIRSTLink":
                return await self.provider_service.create_quote(finance_application, endorsement_uid,down_payment_perc = down_payment_perc, monthly_installments = monthly_installments)
            else:
                return await self.provider_service.create_quote(finance_application, endorsement_uid)
        
        except Exception as e:
            self._notify_error(f"Error creating quote for {self.provider.short_name}: {e}")
            return None
    
    async def refresh_quote(self, quote_id: str = None):
        """
        Pulls the latest quote details from the provider for the given quote ID.

        Args:
            quote_id (str): The ID of the quote to refresh.

        Returns:
            FAQuoteDTO: The refreshed quote details.

        Raises:
            None
        """

        if not quote_id:
            slack_message = f"Refresh Quote: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.refresh_quote(quote_id)
        return response
    
    async def get_payment_url(self, finance_application: FinanceApplicationDTO, quote_id: str = None) -> str:
        """
        Retrieves the payment URL for the given quote ID using the provider service.
        This URL is used for the insured to make payments related to their finance application.

        This could be either be the PAVO payment URL or the provider's payment URL, dependin gon the provider.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to get the payment URL.
            quote_id (str): The ID of the quote to refresh.

        Returns:
            str: The payment URL for the quote.

        Raises:
            None
        """

        if not quote_id:
            slack_message = f"Get Payment URL: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.get_payment_url(finance_application, quote_id)

        return response

    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0, collected_amount: decimal.Decimal = 0):
        """
        Processes the quote for the given quote ID using the provider service.
        This will send a processing request to the provider to initiate the activation of the quote.

        Args:
            quote_id (str): The ID of the quote to process.
            dp_amount (decimal.Decimal, optional): The down payment amount to be processed. Defaults to 0.
            collected_amount (decimal.Decimal, optional): The amount collected. Defaults to 0.

        Returns:
            dict: The response from the provider service after processing the quote.

        Raises:
            None
        """
        
        if not quote_id:
            slack_message = f"Refresh Quote: No QuoteID passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.provider_service.process_quote(quote_id, dp_amount)

        return response

    async def get_account_details(self, account_number: str = None):
        """
        Pull the account details for a given account number from the provider service.
        This will contain details such as the account balance, payment history, and other relevant information.

        Args:
            account_number (str): The account number for which to retrieve details.

        Returns:
            dict: The account details for the specified account number.

        Raises:
            None
        """
        
        response = await self.provider_service.get_account_details(account_number)

        return response
    
    async def get_quote_details(self, quote_number: str = None):
        """
        Pull the quote details for a given quote number from the provider service.
        This will contain details such as the quote amount, terms, and other relevant information.

        Args:
            quote_number (str): The quote number for which to retrieve details.

        Returns:
            dict: The quote details for the specified quote number.

        Raises:
            None
        """

        response = await self.provider_service.get_quote_details(quote_number)

        return response