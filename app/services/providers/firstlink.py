from datetime import datetime
from app.core.log import logger
import os
import aiohttp
import decimal
import time
import html
import re
import base64
import json
import uuid
from sqlalchemy.orm import Session
from pydantic import BaseModel
from lxml import etree
from typing import Optional
import traceback


from app.models.application.application import Application
from app.models.application.policy import Policy
from app.models.application.policy_intermediary import PolicyIntermediary
from app.models.provider.provider_agency import ProviderAgency
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.models.application.endorsement import Endorsement
from app.models.application.endorsement_policy import EndorsementPolicy
from app.models.application.policy import Policy
from app.models.line_of_business import LineOfBusiness
from app.models.application.fee import Fee
from app.models.application.endorsement_policy_fee import EndorsementPolicyFee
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

from app.repository.policy_intermediaries_repository import PolicyIntermediariesRepository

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
        self.endorsement_uid = None
        self.effective_date=None
    
    async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None ,down_payment_perc: int = 20,monthly_installments: int = 9) -> FAQuoteDTO:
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
        
        # Generate unique request ID for tracking
        request_id = str(uuid.uuid4())[:8]
        request_start = datetime.now()
        
        logger.info(
            f"[FIRSTLINK-TRACE-{request_id}] START create_quote",
            extra={
                "request_id": request_id,
                "application_id": finance_application.application_id,
                "provider": self.provider.short_name,
                "timestamp": request_start.isoformat(),
                "endorsement_uid": endorsement_uid
            }
        )
        
        self.finance_application = finance_application
        self.endorsement_uid= endorsement_uid

        if self.endorsement_uid:
            return await self.import_ap_quote()
        
        quote_request_body_data = await self.generate_body_data(down_payment_perc = down_payment_perc, monthly_installments = monthly_installments)
    
        logger.debug(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
        
        headers = {
            "Content-Type": "text/plain",
        }

        # Log before API call
        logger.info(
            f"[FIRSTLINK-TRACE-{request_id}] PRE-API-CALL",
            extra={
                "request_id": request_id,
                "application_id": finance_application.application_id,
                "url": self.url,
                "timestamp": datetime.now().isoformat()
            }
        )

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=quote_request_body_data, headers=headers) as response:
                # Log after API response
                logger.info(
                    f"[FIRSTLINK-TRACE-{request_id}] POST-API-CALL",
                    extra={
                        "request_id": request_id,
                        "application_id": finance_application.application_id,
                        "response_status": response.status,
                        "duration_ms": (datetime.now() - request_start).total_seconds() * 1000,
                        "timestamp": datetime.now().isoformat()
                    }
                )
                
                if response.status == 200:
                    response_text = await response.text()
                    logger.info(f"[FIRSTLINK-TRACE-{request_id}] SUCCESS", extra={"response_text": response_text})
                    quote_data = await self.process_quote_response(response_text, session)        
                    
                    if quote_data is None:     
                            return None
                    
                    return FAQuoteDTO(**quote_data)
                else:
                    response_text = await response.text()
                    logger.error(f"[FIRSTLINK-TRACE-{request_id}] FAIL", extra={"response_text": response_text})
                    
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
        
        process_quote_body_data = await self.process_quote_request_body(dp_amount)
        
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

    async def process_quote_request_body(self, dp_amount=0):        
        """
        Generates the request body for processing a quote in FirstLink.

        Args:
            dp_amount (decimal.Decimal, optional): The down payment amount. Defaults to 0.

        Returns:
            dict: The request body data for processing the quote.

        Raises:
            None.
        """
        quote = self.db.query(Quote).filter(Quote.quote_id == self.quote_id).first()
        agency_cred = self.get_credential_by_quote(quote)
        auth = {
                'UserName': agency_cred.username,
                'Password': agency_cred.password,
                'PortfolioCode': os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper()),
                'UserType': 'Entity'
            }

        return {
            "Request": {
                "Authentication": auth,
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
        try:
            quote = self.db.query(Quote).filter(Quote.external_identifiers.contains(f"'{account_number}'")).first()
            
            if not quote:
                logger.error(f"No Quote found for Account Number: {account_number}")
                return None

            if not self.provider:
                logger.error(f"Provider not set for this FirstLinkService instance. AccountNumber={account_number}")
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

                            logger.info("First Link Account Details Response JSON", extra={"response_json": response_json})

                            account_info = response_json.get("AccountInformation")

                            current_amount_due = float(account_info.get('CurrentAmtDue', 0.0))
                            if current_amount_due == 0:
                                current_amount_due = float(account_info.get('InstallmentAmount', 0.0))

                            # The response data also contains payment history, which we can use to check for payments in our system
                            self.check_payments(response_json.get("PaymentsHistory"), quote)

                            installments = response_json.get("InstallmentSchedules", [])
                            payment_amount = float(account_info.get('InstallmentAmount', 0.0))
                            current_due_date_str = account_info.get('NextDueDate')

                            if current_due_date_str:
                                current_due_date = datetime.strptime(current_due_date_str, "%m/%d/%Y").date()
                                for installment in installments:
                                    inst_due_date_str = installment.get("DueDate")
                                    if not inst_due_date_str:
                                        continue
                                    try:
                                        inst_due_date = datetime.strptime(installment.get("DueDate"), "%m/%d/%Y").date()
                                        if inst_due_date == current_due_date:
                                            raw_amount = installment.get("Amount", "0.0")
                                            clean_amount = re.sub(r"[^\d.]", "", str(raw_amount))  
                                            amount = float(clean_amount)
                                            payment_amount = amount
                                            break
                                    except Exception as e:
                                        logger.error("Date parse error", extra={"error": e})
                                        continue
                            
                            next_due_date = None
                            next_due_str = account_info.get('NextDueDate', "").strip()
                            if next_due_str:
                                next_due_date = datetime.strptime(next_due_str, "%m/%d/%Y").date()
                            
                            return_data = {
                                'quote_id': None,
                                'payment_amount': payment_amount,
                                'next_payment_due_date': next_due_date, #datetime.strptime(account_info.get('NextDueDate', "1/1/1970"), "%m/%d/%Y").date(),
                                'current_amount_due': payment_amount,
                                'late_fee': float(0.0),
                                'cancellation_fee': float(0.0),
                                'primary_status': account_info.get("AccountStatus", "unknown"),
                                'secondary_status': account_info.get("SecondaryAccountStatus", "unknown"),
                            }
                            
                            return return_data
                        else:
                            response_text = await response.text()
                            logger.error("FAIL First Link Account Details", extra={"response_text": response_text})

                            slack_message = f"Get Account Summary for AccountNumber: {account_number} failed with status code {response.status}: {response_text}"
                            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                            return None
                        
            except Exception as e:
                logger.error("FAIL First Link Account Details", extra={"error": e})
                slack_message = f"Get Account Summary for AccountNumber: {account_number} failed with exception: {e}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                
        except Exception as e:        
            tb = traceback.format_exc()
            logger.error(
                f"ERROR FAIL First Link Account Details for account_number={account_number}.\n"
                f"Exception: {e}\nTraceback:\n{tb}"
            )
            slack_message = f"Get Account Summary for AccountNumber: {account_number} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None        
    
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
    
    def create_xml_element(self, tag, text=None, nsmap=None, **attributes):
        element = etree.Element(tag, nsmap=nsmap, **attributes)
        if text:
            element.text = text
        return element

    def model_to_xml(self, model: BaseModel, root: etree.Element, namespace_prefix=None) -> etree.Element:
        for field_name, field_value in model:
            # Skip fields with no meaningful value:
            if field_value is None or (isinstance(field_value, str) and not field_value.strip()):
                continue
            if isinstance(field_value, list) and not field_value:
                continue
            
            if field_name == 'E_Mail':
                tag = "E-Mail"
            else:
                tag = field_name
            
            if namespace_prefix and (isinstance(field_value, BaseModel) or isinstance(field_value, list) or field_name == 'Policy_Count'):
                tag = f"{{TemporaryQuote}}{tag}"
            if isinstance(field_value, BaseModel):
                child = self.create_xml_element(tag)
                self.model_to_xml(field_value, child, namespace_prefix)
                root.append(child)
            elif field_name == 'Policy_Count':
                child = self.create_xml_element(tag, text=field_value)
                root.append(child)
            elif isinstance(field_value, list):
                for item in field_value:
                    child = self.create_xml_element(tag)
                    self.model_to_xml(item, child, namespace_prefix)
                    root.append(child)
            else:
                if field_value is not None:
                    root.set(tag, str(field_value))
                #else:
                    #root.set(tag, "")
        return root
    
    def extract_xml_field_lxml(self, other_info_xml: str, field_name: str) -> Optional[str]:
        """
        Dynamically extracts the value of a specified field from the OtherInfo XML string.

        :param other_info_xml: XML string containing OtherInfo data.
        :param field_name: The XML tag name to extract the value from.
        :return: The text content of the specified field, or None if not found.
        """
        print("==========================================================================")
        print(f"Extracting '{field_name}' from OtherInfo XML")
        print("==========================================================================")

        try:
            if not other_info_xml:
                print("Warning: Empty OtherInfo XML string provided.")
                return None

            wrapped_other_info_xml = f'<OtherInfoInner>{other_info_xml}</OtherInfoInner>'
            # Parse the OtherInfo XML string
            root = etree.fromstring(wrapped_other_info_xml.encode('utf-8'))
            
            print(f"Root: {root}")

            # Use XPath to find the specified field element
            xpath_expression = f'//{field_name}'
            elements = root.xpath(xpath_expression)

            print(f"XPath Expression: {xpath_expression}")
            print(f"Elements: {elements}")

            if elements and elements[0].text:
                extracted_value = elements[0].text.strip()
                print(f"Extracted '{field_name}': {extracted_value}")
                return extracted_value
            else:
                print(f"Info: Field '{field_name}' not found in OtherInfo XML.")
                return None

        except etree.XMLSyntaxError as e:
            print(f"Error: XML Parsing Failed - {e}")
            return None
        except Exception as e:
            print(f"Error: An unexpected error occurred - {e}")
            return None
              

    async def create_endorsement_quote(self) -> dict:
        """
        Collects and prepares endorsement-related quote data to be used in an Additional Premium (AP) quote.

        This function:
        - Retrieves the accepted quote for the application.
        - Extracts `QuoteNumber` or `AccountNumber` from external identifiers.
        - Loads the related endorsement and its policies.
        - Fetches fee details (earned taxes, broker fees, financed taxes).
        - Retrieves carrier and line of business information.
        - Formats all data into a dictionary used to generate the APQuote request.

        Returns:
            dict: A structured dictionary containing policy, carrier, and fee information needed for ImportAPQuote.
        Raises:
            Exception: If required data such as quote, endorsement, or identifiers is missing.
        """
        
        # Retrieve the accepted quote for the given application
        accepted_quote = self.db.query(Quote).filter(
            Quote.application_id == self.finance_application.application_id,
            Quote.status == "accepted",
            Quote.endorsement_uid.is_(None),
            Quote.deleted_at.is_(None)
        ).first()

        if not accepted_quote:
            raise Exception("Accepted quote not found.")

        external_identifiers = accepted_quote.external_identifiers
        external_identifiers = external_identifiers.replace("'", "\"")
        external_identifiers = json.loads(external_identifiers)
        quote_number = external_identifiers.get("QuoteNumber")
        account_number = external_identifiers.get("AccountNumber")

        if quote_number:
            self.quote_id = quote_number
        elif not quote_number and not account_number:
                raise Exception("QuoteNumber not found in external_identifiers")

        endorsement = (
            self.db.query(Endorsement)
            .filter(
                Endorsement.endorsement_uid == self.endorsement_uid,
                Endorsement.deleted_at.is_(None)
            )
            .first()
        )
        if not endorsement:
            raise Exception(f"Endorsement with UID {self.endorsement_uid} not found.")

        # Retrieve the policies related to the endorsement
        endorsement_policies = (
            self.db.query(EndorsementPolicy)
            .filter(
                EndorsementPolicy.endorsement_uid == endorsement.endorsement_uid,
                EndorsementPolicy.deleted_at.is_(None)
            )
            .all()
        )

        # Prepare the policies list 
        policies_list = []
        for ep in endorsement_policies:
            policy = (
                self.db.query(Policy)
                .filter(
                    Policy.policy_uid == ep.policy_uid,
                    Policy.deleted_at.is_(None)
                )
                .first()
            )

            policy_number = policy.policy_number if policy.policy_number else "TBD"
            policy_term = policy.policy_term if policy.policy_term else 12
            days_to_cancel = policy.days_to_cancel if policy.days_to_cancel else 0

            coverage_code = "GL"  # Default fallback
            coverage_code = self.get_coverage_name(policy)
            # Get carrier_code (reference)
            carrier_info = {}

            if policy.carrier_uid:
                carrier = (
                    self.db.query(ProviderCarrier)
                    .filter(
                        ProviderCarrier.carrier_uid == policy.carrier_uid,
                        ProviderCarrier.provider_uid == self.provider.provider_uid
                    )
                    .first()
                )
                
                if carrier:
                    carrier_info["Carrier_Code"] = carrier.reference
                else:
                    logger.warning(f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) ")
                    slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid})"
                    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                    carrier_obj = policy.carrier
                    if carrier_obj:
                        carrier_info["Carrier_Name"] = carrier_obj.name
                        if carrier_obj.address:
                            carrier_info["Carrier_Address"] = carrier_obj.address.address1
                            carrier_info["Carrier_City"] = carrier_obj.address.city
                            carrier_info["Carrier_Region"] = carrier_obj.address.state
                            zip_code = str(carrier_obj.address.zip).zfill(5)
                            if "-" not in zip_code:
                                zip_code = f"{zip_code}-1234"
                            carrier_info["Carrier_Postal_Code"] = zip_code
                            carrier_info["Carrier_Country"] = "US"

            provider_intermediary = self.get_intermediary_code(policy.policy_intermediaries[0])
            if "GA_Code" in provider_intermediary:
                GA_info = provider_intermediary
            else:
                policy_itermediary = PolicyIntermediariesRepository(self.db)
                GA_info = policy_itermediary.get_policy_itermediary_data(policy.policy_uid)
            # Get the premium from EndorsementPolicy
            premium = (
                self.db.query(EndorsementPolicy)
                .filter(EndorsementPolicy.endorsement_uid == endorsement.endorsement_uid,
                        EndorsementPolicy.policy_uid == ep.policy_uid)
                .first()
            )
            premium_amount = premium.premium if premium else 0
            id = premium.id if premium else None

            # Get Financed_Taxes_Fees from EndorsementPolicyFee
            financed_taxes_fees = 0
            earned_taxes_fees = 0
            earned_broker_fee = 0
            
            if id:
                endorsement_policy_fees = (
                    self.db.query(EndorsementPolicyFee)
                    .filter(EndorsementPolicyFee.endorsement_policy_id == id)
                    .all()
                )

                for fee in endorsement_policy_fees:
                    fee_record = self.db.query(Fee).filter(Fee.id == fee.fee_id).first()
                    if fee_record:
                        if fee_record.fee_type_id == 3:
                            # Taxes to be financed
                            financed_taxes_fees += float(fee_record.amount)
                        elif fee_record.fee_type_id == 1:
                            # Earned Taxes
                            earned_taxes_fees += float(fee_record.amount)
                        elif fee_record.fee_type_id == 2:
                            # Earned Broker Fee
                            earned_broker_fee += float(fee_record.amount)

            effective_date = ep.effective_date if ep.effective_date else datetime.now().date()
            
            # Format effective date as M/d/yyyy as required by the API (ImportApQuote)
            if isinstance(effective_date, str):
                effective_date = datetime.strptime(effective_date, "%Y-%m-%d").date()
            effective_date_str = effective_date.strftime("%-m/%-d/%Y") if hasattr(effective_date, 'strftime') else str(effective_date)
            self.effective_date = effective_date_str

            # Add policy information to the policies_list
            policies_list.append({
                "Policy_Number": policy_number,
                "Policy_Term": str(policy_term),
                "Days_To_Cancel": str(days_to_cancel),
                "Coverage_Code": coverage_code,
                "Premium": str(premium_amount),
                "Effective_Date": effective_date_str,
                "Earned_Taxes_Fees": str(earned_taxes_fees),
                "Financed_Taxes_Fees": str(financed_taxes_fees),
                "Earned_Broker_Fee": str(earned_broker_fee),
                **carrier_info,
                **GA_info
            })

            if quote_number:
                policies_list[-1]["Quote_Number"] = str(quote_number)
            elif account_number:
                policies_list[-1]["Account_Number"] = str(account_number)

        # Now update Policy_Count based on the policies under the endorsement
        quote_data = {
            "Policy_Count": len(policies_list),
            "Policies": policies_list
        }
        return quote_data


    async def import_ap_quote(self) -> FAQuoteDTO:
        """
        Sends an ImportAPQuote request to the FirstLink API using the data from the endorsement.
        Constructs and posts the XML payload, processes the response, and returns the FAQuoteDTO.
        Sends error messages to Slack in case of failure.
        """
        if not self.endorsement_uid:
            raise InternalException("Endorsement UID is required for ImportAPQuote")

        endorsement_data = await self.create_endorsement_quote()
        logger.info("Endorsement Data for ImportAPQuote", extra={"endorsement_data": endorsement_data})
        auth_header = await self.get_auth_header()

        # Convert data to XML
        xml_payload = self.generate_import_ap_quote_json(endorsement_data=endorsement_data, auth=auth_header)
        logger.info(f"ImportAPQuote XML Payload:\n{xml_payload}")

        headers = {
            "Content-Type": "text/plain",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=xml_payload, headers=headers) as response:
                response_text = await response.text(errors='ignore')
                if response.status == 200:
                    logger.info(f"Response Text: {response_text}")
                    quote_data = self.process_endorsement_quote_response(response_text)
                    if quote_data is None:
                        return None
                    return FAQuoteDTO(**quote_data)
                else:
                    self.slack_util.send_message(
                        f"ImportAPQuote failed with status {response.status}: {response_text}",
                        os.environ.get("SLACK_ERROR_CHANNEL")
                    )
                    return None



    def generate_import_ap_quote_json(self, endorsement_data: dict, auth: AuthenticationDTO) -> str:
        """
        Builds the ImportAPQuote JSON request payload from endorsement data and authentication header.
        Maps all required policy and customer fields into the proper JSON structure.
        
        :param endorsement_data: The data extracted from the endorsement policies
        :param auth: The AuthenticationDTO containing API credentials
        :return: A JSON string to be sent to the ImportAPQuote endpoint
        """
        request_data = {
            "Request": {
                "Authentication": auth,  # Ensure to use .dict() for the AuthenticationDTO
                "Action": "ImportAPQuote",
                "Data": {
                    "ReturnQuoteInfo": "True",
                    "ReturnPFA": "True",
                    "APQuoteInfo": {
                        "CustomerInfo": {},
                        "PolicyInfo": {
                            "Policy_Count": str(len(endorsement_data["Policies"])),
                            "Policy": []  
                        },
                        "TermsInfo": {
                            "@Create_Quote": "True"
                        }
                    }
                }
            }
        }

        # Add the Quote_Number dynamically (ensure it's included)
        if endorsement_data['Policies'][0].get('Quote_Number'):
            request_data["Request"]["Data"]["APQuoteInfo"]["CustomerInfo"]["@Quote_Number"] = endorsement_data['Policies'][0]['Quote_Number']

        # Add the Account_Number dynamically (ensure it's included)
        if endorsement_data['Policies'][0].get('Account_Number'):
            request_data["Request"]["Data"]["APQuoteInfo"]["CustomerInfo"]["@Account_Number"] = endorsement_data["Account_Number"]

        # Map endorsement data to policy fields and append them to the "Policy" array
        policy_fields = {
            "Policy_Number": "@Policy_Number",
            "Effective_Date": "@Effective_Date",
            "Coverage_Code": "@Coverage_Code",
            "Policy_Term": "@Policy_Term",
            "Days_To_Cancel": "@Days_To_Cancel",
            "Carrier_Code": "@Carrier_Code",
            "Premium": "@Premium",
            "Earned_Taxes_Fees": "@Earned_Taxes_Fees",
            "Financed_Taxes_Fees": "@Financed_Taxes_Fees",
            "Carrier_Name": "@Carrier_Name",
            "Carrier_Address": "@Carrier_Address",
            "Carrier_City": "@Carrier_City",
            "Carrier_Region": "@Carrier_Region",
            "Carrier_Postal_Code": "@Carrier_Postal_Code",
            "Carrier_Country": "@Carrier_Country",
            "GA_Code": "@GA_Code",
            "GA_Name": "@GA_Name",
            "GA_Address": "@GA_Address",
            "GA_City": "@GA_City",
            "GA_Region": "@GA_Region",
            "GA_Country": "@GA_Country",
            "GA_Postal_Code": "@GA_Postal_Code",
            "GA_Phone": "@GA_Phone"
        }

        # Loop through each policy in the "Policies" array and map fields
        for policy in endorsement_data.get("Policies", []):
            policy_data = {}

            for data_key, xml_key in policy_fields.items():
                if data_key in policy and policy[data_key] is not None:
                    policy_data[xml_key] = str(policy[data_key])
            request_data["Request"]["Data"]["APQuoteInfo"]["PolicyInfo"]["Policy"].append(policy_data)

        if "Earned_Broker_Fee" in endorsement_data and endorsement_data["Earned_Broker_Fee"]:
            request_data["Request"]["Data"]["APQuoteInfo"]["TermsInfo"]["@Earned_Broker_Fee"] = str(endorsement_data["Earned_Broker_Fee"])

        # Convert the dictionary to JSON format
        return json.dumps(request_data, indent=4)
    
    def process_endorsement_quote_response(self,response_text):
        """
        Parses the JSON response from the ImportAPQuote API.
        Extracts payment terms and decodes the PFA document from base64.
        
        :param response_text: The raw JSON string response from the API
        :return: A dictionary containing quote data and decoded PFA content
        """
        logger.info("[PAPI-696] Starting process_endorsement_quote_response", extra={"initial_quote_id": self.quote_id})
        
        try:
            response_dict = json.loads(response_text)
        except json.JSONDecodeError as e:
            # Handle error if response is not a valid JSON string
            logger.info("[PAPI-696] Failed to parse JSON response", extra={"error": str(e), "quote_id": self.quote_id})
            raise ValueError(f"Invalid JSON response: {e}")

        # Now safely access the dictionary contents
        data = response_dict.get("Data", {})
        ap_quote_info = data.get("APQuoteInfo", {})

        result_text = data.get("Result", "")
        quote_id = None
        if result_text.startswith("New AP Quote Number:"):
            try:
                quote_id = result_text.split(":")[1].strip()
                logger.info("[PAPI-696] Extracted new quote ID from result text", extra={
                    "old_quote_id": self.quote_id,
                    "new_quote_id": quote_id,
                    "result_text": result_text
                })
            except (IndexError, ValueError):
                logger.info("[PAPI-696] Failed to extract quote ID from result text", extra={
                    "result_text": result_text,
                    "current_quote_id": self.quote_id
                })
                quote_id = None

        first_payment_due_str = self.effective_date

        if first_payment_due_str:
            try:
                # Convert the date string (MM/DD/YYYY) to datetime object
                parsed_date = datetime.strptime(first_payment_due_str, "%m/%d/%Y")
                # Reformat it to YYYY-MM-DD
                first_payment_due_formatted = parsed_date.strftime("%Y-%m-%d")
            except ValueError as ve:
                logger.info("[PAPI-696] Failed to parse first payment due date", extra={
                    "error": str(ve),
                    "date_string": first_payment_due_str,
                    "quote_id": quote_id
                })
                first_payment_due_formatted = None
        else:
            first_payment_due_formatted = None

        quote_terms = {
            "due_at_signing": ap_quote_info.get("DownPayment"),
            "amount_financed": ap_quote_info.get("AmountFinanced"),
            "number_of_payments": ap_quote_info.get("NumberOfInstallments"),
            "payment_amount": ap_quote_info.get("InstallmentAmount"),
            'first_payment_due': first_payment_due_formatted,
            'effective_apr': ap_quote_info.get("APR"),
            'finance_charge': ap_quote_info.get("FinanceCharge"),
        }

        pfa_base64 = data.get("PFA")
        pfa_binary = None
        if pfa_base64:
            try:
                pfa_binary = base64.b64decode(pfa_base64)
                logger.info("[PAPI-696] Successfully decoded PFA binary", extra={"quote_id": quote_id})
            except Exception as e:
                logger.info("[PAPI-696] Failed to decode PFA base64", extra={
                    "error": str(e),
                    "quote_id": quote_id
                })
                pfa_binary = None

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': quote_id,
            'quote_id': quote_id,
            'quote_terms': quote_terms,
            'external_identifiers': {
                'importId': "",
                'QuoteNumber': quote_id,
            }
        }

        if pfa_binary:
            quote_data['pfa_binary'] = pfa_binary

        # Log the final state without nested dictionaries
        logger.info("[PAPI-696] Completed process_endorsement_quote_response", extra={
            "initial_quote_id": self.quote_id,
            "final_quote_id": quote_id,
            "provider_uid": self.provider.provider_uid,
            "due_at_signing": quote_terms.get("due_at_signing"),
            "amount_financed": quote_terms.get("amount_financed"),
            "number_of_payments": quote_terms.get("number_of_payments"),
            "payment_amount": quote_terms.get("payment_amount"),
            "first_payment_due": quote_terms.get("first_payment_due"),
            "effective_apr": quote_terms.get("effective_apr"),
            "finance_charge": quote_terms.get("finance_charge")
        })

        return quote_data
