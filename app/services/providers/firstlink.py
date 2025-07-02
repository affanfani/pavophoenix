from datetime import datetime
import os
import aiohttp
import decimal
import time
import html
import re
import base64
import json
from sqlalchemy.orm import Session
from pydantic import BaseModel
from lxml import etree

from app.models.application.application import Application
from app.models.application.policy import Policy
from app.models.application.policy_intermediary import PolicyIntermediary
from app.models.provider.provider_agency import ProviderAgency
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.schemas.finance_application import QuoteDTO as FAQuoteDTO
from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.provider.pbs import (
    PolicyDTO,
)

from app.schemas.provider.firstlink import (
    FirstLinkRequestDTO,
    AuthenticationDTO,
    QuoteIDDTO
)

from app.models.provider.provider import Provider
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness
from app.models.provider.provider_carrier import ProviderCarrier
from app.models.application.quote import Quote

from app.services.agency import AgencyService
from app.services.finance_application import FinanceApplicationService
from app.services.providers.pbs_base import PBSBaseService
from app.services.providers.provider_contract import ProviderContract

from app.utils.exceptions import InternalException
from app.utils.slack import Slack

from app.core.log import logger

class FirstLinkService(PBSBaseService):

    slack_util = Slack()
    quote_request_schema = FirstLinkRequestDTO
    quote_action = 'GetQuote'
    
    def __init__(self, db: Session, provider: Provider = None):
        logger.info("Initializing FirstLink Service", extra={"start_time": time.time()})
        
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = os.environ.get("PROVIDERS_FIRSTLINK_URL")
        self.rest_url = os.environ.get("PROVIDERS_FIRSTLINK_URL")
        self.quote_id = None
        self.intermediary_uid = None
    
    async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None) -> FAQuoteDTO:
        """
        Creates a quote for the given finance application.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to create a quote.
            endorsement_uid (str, optional): The UID of the endorsement if applicable.

        Returns:
            FAQuoteDTO: The quote data for the created quote.
        
        Raises:
            None.
        """
        
        logger.info(f"Creating quote for FirstLink provider: {self.provider.short_name}")
        
        self.finance_application = finance_application
        quote_request_body_data = await self.generate_body_data()
    
        logger.debug(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
        
        headers = {
            "Content-Type": "text/plain",
        }

        logger.info(f"Creating quote request for provider: {self.provider.short_name}")
        logger.info(self.url)
        logger.info(headers)
        logger.info(quote_request_body_data)

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=quote_request_body_data, headers=headers) as response:
                if response.status == 200:
                    response_text = await response.text()
                    logger.info("SUCCESS FIRST create quote", extra={"response_text": response_text})
                    quote_data = await self.process_quote_response(response_text, session)        
                    
                    if quote_data is None:     
                            return None
                    
                    return FAQuoteDTO(**quote_data)
                else:
                    response_text = await response.text()
                    logger.error("FAIL FIRST create quote", extra={"response_text": response_text})
                    
                    slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                    return None
        
    async def refresh_quote(self, quote_id: str = None) -> FAQuoteDTO:
        """
        Pulls the latest quote details for the given quote ID.

        Args:
            quote_id (str): The ID of the quote to refresh.

        Returns:
            FAQuoteDTO: The refreshed quote details.

        Raises:
            InternalException: If no quote ID is provided.
        """
        
        if not quote_id:
            raise InternalException("No Quote UID found")
        
        self.quote_id = int(quote_id)

        # create finance application object
        quote = self.db.query(Quote).filter(Quote.quote_id == self.quote_id).first()
        application_id = quote.application_id
        fa_service = FinanceApplicationService(self.db, application_id)
        self.finance_application = fa_service.create()

        # Pull the latest Quote data from FIRST Link
        headers = {
            "Content-Type": "text/plain",
        }

        quote_body_data = await self.generate_body_data(method='GetQuoteByID')

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS FIRST refresh quote", extra={"response_text": response_text})
                        quote_data = await self.process_quote_response(response_text, session)

                        if quote_data is None:     
                            return None
                        
                        return FAQuoteDTO(**quote_data)
                    else:
                        response_text = await response.text()
                        logger.error("FAIL FIRST refresh quote", extra={"response_text": response_text})

                        slack_message = f"Refresh Quote for quoteID: {quote_id} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        
                        return None
                    
        except Exception as e:
            slack_message = f"Refresh Quote for quoteID: {quote_id} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

    async def get_payment_url(self, finance_application: FinanceApplicationDTO, quote_id: str = None) -> str:
        """
        Retrieves the payment URL for the given quote ID.
        This URL is used for the insured to make payments related to their finance application.

        In case of FIRST, we will return the PAVO payment url

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to get the payment URL.
            quote_id (str): The ID of the quote to refresh.

        Returns:
            str: The payment URL for the quote.

        Raises:
            InternalException: If no quote ID is provided.
        """
        
        self.finance_application = finance_application
        application = self.db.query(Application).filter(Application.id == self.finance_application.application_id).first()
        
        return f"https://portal.pavoinsure.com/insured/dashboard/{application.application_uid}"
    
    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0):
        """
        Processes the quote for the given quote ID using the provider service.
        This will send a processing request to the provider to initiate the activation of the quote.

        Args:
            quote_id (str): The ID of the quote to process.
            dp_amount (decimal.Decimal, optional): The down payment amount. Defaults to 0.
            collected_amount (decimal.Decimal, optional): The amount collected. Defaults to 0.

        Returns:
            dict: The response after processing the quote.

        Raises:
            InternalException: If no quote ID is provided.
        """

        logger.info("Processing quote for FirstLink", extra={"quote_id": quote_id, "dp_amount": dp_amount})
        if not quote_id:
            raise InternalException("No Quote UID found")
        
        self.quote_id = int(quote_id)
        
        headers = {
            "Content-Type": "text/plain",
        }
        
        process_quote_body_data = await self.process_quote_request_body(dp_amount, self.quote_id)
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, json=process_quote_body_data, headers=headers) as response:
                    print(f"ProviderService - Process Quote Response: {response.status}")
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS FIRST process quote", extra={"response_text": response_text})
                        
                        return json.loads(response_text)
                    else:
                        response_text = await response.text()
                        logger.error("FAIL FIRST process quote", extra={"response_text": response_text})

                        slack_message = f"Process Quote for quoteID: {quote_id} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Process Quote for quoteID: {quote_id} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

    async def process_quote_response(self, response, session):
        """
        Processes the response from the quote request endpoint, so it can be used to create or refresh the quote.

        Args:
            response (str): The XML response from the FirstLink API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.

        Returns:
            dict: The quote data extracted from the response.

        Raises:
            None.
        """
        
        inner_root = self.prepare_inner_root(response)
        
        # Extract desired fields
        quote_information = inner_root.find('.//QuoteInformation')
        if quote_information is None:
            logger.warning("QuoteInformation element not found in the response.")
            return None
        
        other_info_element = quote_information.find('OtherInfo')
        if other_info_element is not None:
            # Serialize child elements to string
            quote_other_info = ''.join([etree.tostring(child, encoding='unicode') for child in other_info_element])
        else:
            logger.warning("OtherInfo element not found in the QuoteInformation.")
            quote_other_info = None
        
        logger.debug(f"First Link - Quote Other Info: {quote_other_info}", extra={"QuoteNumber": quote_information.find('QuoteNumber').text})
        
        first_installment_due_str = self.extract_xml_field_lxml(quote_other_info, "FirstInstallmentDueDate")
        if first_installment_due_str:
            try:
                parsed_date = datetime.strptime(first_installment_due_str, "%m/%d/%Y")
                first_installment_due_formatted = parsed_date.strftime("%Y-%m-%d")
            except ValueError as ve:
                logger.error(f"Date Parsing Error: {ve}", extra={"FirstInstallmentDueDate": first_installment_due_str})
                first_installment_due_formatted = None
        else:
            logger.warning("FirstInstallmentDueDate element is empty or missing.")
            first_installment_due_formatted = None

        quote_terms = {
            'due_at_signing': quote_information.find('DownPayment').text,
            'amount_financed': quote_information.find('AmountFinanced').text,
            'number_of_payments': quote_information.find('NumberOfInstallments').text,
            'payment_amount': quote_information.find('InstallmentAmount').text,
            'first_payment_due': first_installment_due_formatted,
            'effective_apr': quote_information.find('APR').text,
            'finance_charge': quote_information.find('FinanceCharge').text,
        }

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': quote_information.find('QuoteNumber').text,
            'quote_id': quote_information.find('QuoteNumber').text,
            'quote_terms': quote_terms,
            'external_identifiers': {
                'QuoteNumber': quote_information.find('QuoteNumber').text,
            }
        }

        logger.debug("First Link - Quote Data", extra={"quote_data": quote_data})
        
        # Extract the PFA field
        pfa_element = inner_root.find('.//PFA')
        pfa_base64 = pfa_element.text if pfa_element is not None else None

        # Decode the Base64 PFA content to binary
        if pfa_base64:
            pfa_binary = base64.b64decode(pfa_base64)
        else:
            logger.error("PFA content is missing in the response.")
            
            slack_message = f"FirstLink - PFA content is missing."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            
            raise ValueError("PFA content is missing.")
        
        quote_data['pfa_binary'] = pfa_binary

        return quote_data
    
    def prepare_inner_root(self, response):
        """
        Prepares the inner root XML element from the response string.

        Args:
            response (str): The XML response string from the FirstLink API.

        Returns:
            etree.Element: The inner root XML element.

        Raises:
            None.
        """
        
        # Decode HTML entities
        decoded_response = response
        
        # Extract the actual XML content using a regular expression
        xml_content_match = re.search(r'<QuoteResponse>(.*?)</QuoteResponse>', decoded_response, re.DOTALL)
        if xml_content_match:
            import_quote_result = xml_content_match.group(1).strip()
        else:
            slack_message = "FIRST - Could not find the QuoteResponse content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None
        
        # Decode the inner XML entities
        inner_xml = html.unescape(import_quote_result)

        wrapped_inner_xml = f'<Root>{inner_xml}</Root>'
        wrapped_inner_xml = wrapped_inner_xml.strip()
        wrapped_inner_xml = wrapped_inner_xml.encode('utf-8').decode('utf-8-sig')

        # convert special character & to &amp;
        wrapped_inner_xml = wrapped_inner_xml.replace("&", "&amp;")

        # Parse the inner XML
        try:
            parser = etree.XMLParser(remove_blank_text=True, recover=False)
            inner_root = etree.fromstring(wrapped_inner_xml.encode('utf-8'))

            return inner_root

        except etree.XMLSyntaxError as e:
            logger.error(f"XML Syntax Error: {e}", extra={"wrapped_inner_xml": wrapped_inner_xml})
            return None

    def get_credential(self):
        """
        Retrieves the authentication credentials for the intermediary associated with the finance application.

        Args:
            None.

        Returns:
            ProviderIntermediary: The credentials of the intermediary associated with the finance application.

        Raises:
            None.
        """
        
        for policy in self.finance_application.policies:
            intermediary_uid = policy.intermediary.uid

            credentials = (
                self.db.query(ProviderIntermediary)
                .filter(
                    ProviderIntermediary.intermediary_uid == intermediary_uid,
                    ProviderIntermediary.provider_uid == self.provider.provider_uid
                    ).first()
                )
            
            if credentials.username and credentials.password:
                return credentials
            
        return None
    
    def get_credential_by_quote(self, quote: Quote):
        """
        Retrieves the authentication credentials for the intermediary associated with the finance application, based on a given quote.

        Args:
            Quote: The quote for which to retrieve the credentials.

        Returns:
            ProviderIntermediary: The credentials for the intermediary associated with the finance application.

        Raises:
            None.
        """
        
        application = self.db.query(Application).filter(Application.id == quote.application_id).first()

        policies = self.db.query(Policy).filter(Policy.application_id == application.id).all()

        for policy in policies:
            intermediary = self.db.query(PolicyIntermediary).filter(
                PolicyIntermediary.policy_uid == policy.policy_uid,
                PolicyIntermediary.placement == 1,
                PolicyIntermediary.deleted_at == None
            ).first()

            intermediary_uid = intermediary.intermediary_uid

            credentials = (
                self.db.query(ProviderIntermediary)
                .filter(
                    ProviderIntermediary.intermediary_uid == intermediary_uid,
                    ProviderIntermediary.provider_uid == self.provider.provider_uid
                    ).first()
                )
            
            if credentials:
                return credentials
                
        return None
    
    async def generate_quote_id_data(self): 
        """
        Collects the necessary data to make a quote info request.

        Args:
            None.

        Returns:
            QuoteIDDTO: The data required to make a quote info request.

        Raises:
            None.
        """
        
        quote_id_data = {
            'QuoteNumber': self.quote_id,
            'ReturnPFA': True,
        }
        quote_data = {
            'Authentication': await self.get_auth_header(),
            'Data': quote_id_data,
        }
        
        return QuoteIDDTO(**quote_data)

    async def process_quote_request_body(self, dp_amount=0, quote_id: int = None):        
        """
        Generates the request body for processing a quote in FirstLink.

        Args:
            dp_amount (decimal.Decimal, optional): The down payment amount. Defaults to 0.

        Returns:
            dict: The request body data for processing the quote.

        Raises:
            None.
        """
        
        quote = self.db.query(Quote).filter(Quote.quote_id == quote_id).first()
        
        if not quote:
            logger.error(f"No Quote found for Quote ID: {quote_id}")
            return None

        agency_cred = self.get_credential_by_quote(quote)
        
        if agency_cred is None:
            return None

        return {
            "Request": {
                "Authentication": {
                    'UserName': agency_cred.username,
                    'Password': agency_cred.password,
                    'PortfolioCode': os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper()),
                    'UserType': 'Entity'
                },
                "Action": "ProcessQuote",
                "Data": {
                    "QuoteNumber": self.quote_id,
                    "AgentDPCollectedAmount": float(dp_amount),
                    "AgentAdditionalPymtsCollectedAmount": 0
                }
            }
        }

    async def get_account_details(self, account_number: str = None):
        """
        Gets the account details for the given account number from First Link.

        Args:
            account_number (str): The account number to retrieve details for.
        
        Returns:
            dict: A dictionary containing the account details including quote ID, payment amount, next payment due date, ...
        
        Raises:
            None.
        """
        
        quote = self.db.query(Quote).filter(Quote.external_identifiers.contains(f"'{account_number}'")).first()
        
        if not quote:
            logger.error(f"No Quote found for Account Number: {account_number}")
            return None

        agency_cred = self.get_credential_by_quote(quote)
        
        headers = {
            "Content-Type": "application/json",
        }
        
        request_data = {
            "authInfo": {
                "UserName": agency_cred.username,
                "Password": agency_cred.password,
                "PortfolioCode": "900",
                "UserType": "Entity"
            },
            "accountNumber": account_number,
        }
        
        try:
            url = os.environ.get("PROVIDERS_FIRSTLINK_API_BASE_URL") + "/ExternalServices/WS/First/FirstService.svc/GetCustomerAccountInfo"
            
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=request_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS First Link Account Details", extra={"response_text": response_text})

                        response_json = await response.json()

                        account_info = response_json.get("AccountInformation")

                        current_amount_due = float(account_info.get('CurrentAmtDue', 0.0))
                        if current_amount_due == 0:
                            current_amount_due = float(account_info.get('InstallmentAmount', 0.0))

                        # The response data also contains payment history, which we can use to check for payments in our system
                        self.check_payments(response_json.get("PaymentsHistory"), quote)
                        
                        return_data = {
                            'quote_id': None,
                            'payment_amount': float(account_info.get('InstallmentAmount', 0.0)),
                            'next_payment_due_date': datetime.strptime(account_info.get('NextDueDate', "1/1/1970"), "%m/%d/%Y").date(),
                            'current_amount_due': current_amount_due,
                            'account_balance': float(account_info.get('AccountBalance', 0.0)),
                            'late_fee': float(0.0),
                            'cancellation_fee': float(0.0),
                        }
                        
                        return return_data
                    else:
                        response_text = await response.text()
                        logger.error("FAIL First Link Account Details", extra={"response_text": response_text})

                        slack_message = f"Get Account Summary for AccountNumber: {account_number} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Get Account Summary for AccountNumber: {account_number} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
    
    # Methods to create the XML data
    # ========================================
    
    def create_request_xml(self, request: BaseModel, method="SubmitQuote") -> str:
        root = self.create_xml_element('Request')
        
        auth = self.create_xml_element('Authentication')
        username = self.create_xml_element('UserName', text=request.Authentication.UserName)
        auth.append(username)
        password = self.create_xml_element('Password', text=request.Authentication.Password)
        auth.append(password)
        portfolio_code = self.create_xml_element('PortfolioCode', text=str(request.Authentication.PortfolioCode))
        auth.append(portfolio_code)
        user_type = self.create_xml_element('UserType', text=request.Authentication.UserType)
        auth.append(user_type)
        root.append(auth)

        if method == 'GetQuoteByID':
            action = self.create_xml_element('Action', text='GetQuote')
            root.append(action)
            data = self.create_xml_element('Data')
            return_quote_info = self.create_xml_element('QuoteNumber', text=str(request.Data.QuoteNumber))
            data.append(return_quote_info)
            return_pfa = self.create_xml_element('ReturnPFA', text=str(request.Data.ReturnPFA))
            data.append(return_pfa)
        else:
            action = self.create_xml_element('Action', text='ImportQuote')
            root.append(action)

            data = self.create_xml_element('Data')
            quote_info = self.create_xml_element('{TemporaryQuote}QuoteInfo', nsmap={'tq': 'TemporaryQuote'})
            self.model_to_xml(request.Data.QuoteInfo, quote_info, namespace_prefix='tq')
            data.append(quote_info)
            
            request_options = self.create_xml_element('RequestOptions')
            return_quote_info = self.create_xml_element('ReturnQuoteInfo', text=str(request.Data.RequestOptions.ReturnQuoteInfo))
            request_options.append(return_quote_info)
            return_pfa = self.create_xml_element('ReturnPFA', text=str(request.Data.RequestOptions.ReturnPFA))
            request_options.append(return_pfa)
            data.append(request_options)
        
        root.append(data)

        print(f"FirstLinkService - Request XML: {etree.tostring(root, pretty_print=True, encoding='unicode')}")
        
        return etree.tostring(root, pretty_print=True, xml_declaration=True, encoding='UTF-8').decode('utf-8')
    
    