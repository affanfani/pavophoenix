from abc import ABC, abstractmethod
import os
from pytest import Session

from app.models.provider.provider import Provider
from app.models.provider.provider_carrier import ProviderCarrier
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness
from app.schemas.finance_application import QuoteDTO

from app.utils.slack import Slack
from app.core.log import logger
from sqlalchemy.orm import class_mapper



class ProviderContract(ABC):

    def __init__(self, db: Session, provider: Provider = None):
        self.db = db
        self.provider = provider

    @abstractmethod
    async def create_quote(self, finance_application=None, endorsement_uid=None) -> QuoteDTO:
        """
        Creates a quote for the given finance application.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to create a quote.
            endorsement_uid (str, optional): The UID of the endorsement if applicable.

        Returns:
            ProviderService: An instance of the appropriate provider service class.
        """
        pass

    @abstractmethod
    async def refresh_quote(self, quote_id=None):
        """
        Pulls the latest quote details for the given quote ID.

        Args:
            quote_id (str): The ID of the quote to refresh.

        Returns:
            FAQuoteDTO: The refreshed quote details.
        """
        pass

    @abstractmethod
    async def get_payment_url(self, finance_application=None, quote_id=None):
        """
        Retrieves the payment URL for the given quote ID.
        This URL is used for the insured to make payments related to their finance application.

        This could be either be the PAVO payment URL or the provider's payment URL, dependin gon the provider.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to get the payment URL.
            quote_id (str): The ID of the quote to refresh.

        Returns:
            str: The payment URL for the quote.
        """
        pass

    @abstractmethod
    async def process_quote(self, quote_id=None, dp_amount=0, collected_amount=0):
        """
        Processes the quote for the given quote ID using the provider service.
        This will send a processing request to the provider to initiate the activation of the quote.

        Args:
            quote_id (str): The ID of the quote to process.
            dp_amount (decimal.Decimal, optional): The down payment amount. Defaults to 0.
            collected_amount (decimal.Decimal, optional): The amount collected. Defaults to 0.

        Returns:
            dict: The response after processing the quote.
        """
        pass

    @abstractmethod
    async def get_account_details(self, account_number=None):
        """
        Pull the account details for a given account number.
        This will contain details such as the account balance, payment history, and other relevant information.

        Args:
            account_number (str): The account number for which to retrieve details.

        Returns:
            dict: The account details for the specified account number.
        """
        pass

    @abstractmethod
    async def get_quote_details(self, quote_number=None):
        """
        Pull the quote details for a given quote number.
        This will contain details such as the quote amount, terms, and other relevant information.

        Args:
            quote_number (str): The quote number for which to retrieve details.

        Returns:
            dict: The quote details for the specified quote number.

        Raises:
            None
        """
        pass


    def get_coverage_name(self, policy) -> str:
        """
        Retrieves the coverage name for the given policy.
        """
        lob = policy.line_of_business
        lob_uid = getattr(lob, "uid", None) or getattr(lob, "line_of_business_uid", None)
        coverage = (
            self.db.query(ProviderLineOfBusiness)
            .filter(
                ProviderLineOfBusiness.line_of_business_uid == lob_uid,
                ProviderLineOfBusiness.provider_uid == self.provider.provider_uid,
            )
            .first()
        )

        if not coverage:
            slack_message = (
                f"No Line of Business found for provider "
                f"{self.provider.short_name} ({self.provider.provider_uid}) "
                f"and Line of business UID {lob_uid}"
            )
            
            Slack().send_message(
                slack_message,
                os.environ.get("SLACK_ERROR_CHANNEL")
            )
            return policy.line_of_business.name
        
        return coverage.name
    
    def get_insurance_company(self, policy):
        """
        Retrieves the insurance company details for the given policy.
        """

        provider_carrier = self.db.query(ProviderCarrier).filter(
            ProviderCarrier.carrier_uid == policy.carrier.uid,
            ProviderCarrier.provider_uid == self.provider.provider_uid
        ).first()

        if not provider_carrier:
            slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) and Carrier UID {policy.carrier.uid}"
            
            Slack().send_message(
                slack_message, 
                os.environ.get("SLACK_ERROR_CHANNEL")
            )

            insurance_company = {
                'Name': policy.carrier.name,
                'id': policy.carrier.uid,
            }

            if policy.carrier.address:
                insurance_company['Address1'] = policy.carrier.address.address1
                insurance_company['City'] = policy.carrier.address.city
                insurance_company['State'] = policy.carrier.address.state
                insurance_company['Zip'] = policy.carrier.address.zip
                insurance_company['Country'] = "US"

            return insurance_company
        
        return {
            'SearchCode': provider_carrier.reference,
            'id': policy.carrier.uid,
        }
    
    def get_intermediary(self, policy):
        """
        Retrieves the intermediary details for the given policy.
        """
        if hasattr(policy, "intermediary_uid"):
            inter_uid = policy.intermediary_uid
        else:
            inter_uid = policy.intermediary.uid

        provider_intermediary = self.db.query(ProviderIntermediary).filter(
            ProviderIntermediary.intermediary_uid == inter_uid,
            ProviderIntermediary.provider_uid == self.provider.provider_uid
        ).first()

        if provider_intermediary:
            logger.info("Provider Intermediary", extra={"provider_intermediary": self.to_dict(provider_intermediary)})
            return {
                'SearchCode': provider_intermediary.reference
            }

        logger.warning(f"No intermediary found for UID: {inter_uid} from the supplier {self.provider.provider_uid}")
    
        intermediary_data = policy.intermediary
        intermediary = {
            'Name': intermediary_data.name,
            'ContactName': intermediary_data.name,
        }

        if intermediary_data.address:
            intermediary['Address1'] = intermediary_data.address.address1
            intermediary['Address2'] = intermediary_data.address.address2
            intermediary['City'] = intermediary_data.address.city
            intermediary['State'] = intermediary_data.address.state
            intermediary['Zip'] = intermediary_data.address.zip

        logger.info("Intermediary data", extra={"intermediary": intermediary})
        return intermediary
        

    def to_dict(self, obj):
        if obj is None:
            logger.error("The object passed to to_dict is None.")
            return {}
        
        return {c.key: getattr(obj, c.key) for c in class_mapper(obj.__class__).columns}