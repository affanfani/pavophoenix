from datetime import datetime
import os
import aiohttp
import decimal
import time
import html
import re
import base64
import json
import xml.etree.ElementTree as ET
from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Optional
from lxml import etree

from app.models.application.application import Application
from app.models.application.application_payment import ApplicationPayment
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
from app.services.providers.provider_contract import ProviderContract

from app.utils.exceptions import InternalException
from app.utils.slack import Slack

from app.core.log import logger

class FirstLinkService(ProviderContract):

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        logger.info(f"Initializing FirstLink Service", extra={"start_time": time.time()})
        
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = os.environ.get("PROVIDERS_FIRSTLINK_URL")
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

        logger.info(f"Processing quote for FirstLink", extra={"quote_id": quote_id, "dp_amount": dp_amount})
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
        
        # Decode HTML entities
        decoded_response = html.unescape(response)
        decoded_response = response

        # Extract the actual XML content using a regular expression
        xml_content_match = re.search(r'<QuoteResponse>(.*?)</QuoteResponse>', decoded_response, re.DOTALL)
        if xml_content_match:
            import_quote_result = xml_content_match.group(1).strip()
        else:
            slack_message = f"FIRST - Could not find the ImportQuoteResult content in the response."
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

        except etree.XMLSyntaxError as e:
            logger.error(f"XML Syntax Error: {e}", extra={"wrapped_inner_xml": wrapped_inner_xml})
            return None
        except Exception as e:
            logger.error(f"Unexpected Error: {e}")
            return None
        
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

        logger.debug(f"First Link - Quote Data", extra={"quote_data": quote_data})
        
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
    
    async def generate_body_data(self, method: str = 'SubmitQuote'):
        """
        Generates the XML body data for the request to the FirstLink API.

        Args:
            method (str): The method to be used for the request, e.g., 'SubmitQuote'.

        Returns:
            str: The XML body data for the request.

        Raises:
            None.
        """

        if method == 'SubmitQuote':
            quote = await self.generate_quote_data()
            xml_body_data = self.create_request_xml(quote)
        elif method == 'GetQuoteByID':
            quote = await self.generate_quote_id_data()
            xml_body_data = self.create_request_xml(quote, method='GetQuoteByID')

        return xml_body_data

    async def get_auth_header(self):
        """
        Generates the authentication header for the request to FirstLink.
        For FirstLink, the username and password are retrieved from the intermediary credentials stored in the database.

        Args:
            None.

        Returns:
            AuthenticationDTO: An object containing the authentication details required for the request.

        Raises:
            None.
        """
        
        intermediary_cred = self.get_credential()

        if intermediary_cred is None:
            return None
        
        auth_header_data = {
            'UserName': intermediary_cred.username,
            'Password': intermediary_cred.password,
            'PortfolioCode': 900,
            'UserType': 'Entity'
        }

        return AuthenticationDTO(**auth_header_data)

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

    async def generate_quote_data(self):
        """
        Collect the necessary data to create a quote in PBS format.

        Args:
            None.

        Returns:
            PBSRequestDTO: The data required to create a quote in PBS format.

        Raises:
            None.
        """
        
        customer_info = {
            'Quoting_For': self.finance_application.insured.name[:40],
            'City': self.finance_application.insured.business_address.city[:30],
            'Region': self.finance_application.insured.business_address.state,
            'Postal_Code': self.finance_application.insured.business_address.zip,
            'Address_IsMailing': True,
            'Additional_Address_IsMailing': False,
            'E_Mail': self.finance_application.insured.contact.email,
            'Main_Phone': self.finance_application.insured.contact.phone,
            'Agent_Name': self.finance_application.agency.name,
            'Agent_Address': self.finance_application.agency.address.address1,
            'Agent_City': self.finance_application.agency.address.city,
            'Agent_Region': self.finance_application.agency.address.state,
            'Agent_Postal_Code': self.finance_application.agency.address.zip,
            'Agent_Phone': self.finance_application.agency.contact.phone,
            'Agent_External_ID': self.finance_application.agency.uid,
            'Quote_Profile': 'Commercial',
        }

        # check if insured.name is more than 40 characters
        # if so, add the first 40 characters to Name_1 and the rest, to a max of another 40 characters, to Name_2
        customer_info['Name_1'] = self.finance_application.insured.name[:40]
        if len(self.finance_application.insured.name) > 40:
            customer_info['Name_2'] = self.finance_application.insured.name[40:80]

        # check if business_address.address1 is more than 40 characters
        # if so, add the first 40 characters to Address_Line_1 and the rest, to a max of another 40 characters, to Address_Line_2
        customer_info['Address_Line_1'] = self.finance_application.insured.business_address.address1[:40]
        if len(self.finance_application.insured.business_address.address1) > 40:
            customer_info['Address_Line_2'] = self.finance_application.insured.business_address.address1[40:80]


        broker_fee = 0
        policies = []
        for policy in self.finance_application.policies:
            
            earned_taxes_fees = policy.fees.policy_fee.amount
            financed_taxes_fees = policy.fees.tax_stamp_fee.amount

            return_method = 'Short-Rate' if policy.has_short_rate_terms else 'Pro-Rata'
                
            date_obj = datetime.strptime(policy.effective_date, "%Y-%m-%d")
            effective_date = date_obj.strftime("%m/%d/%Y")

            policy_data = {
                'Effective_Date': effective_date,
                'Coverage_Code': self.get_coverage_name(policy),
                'Policy_Term': str(policy.policy_term),
                'Days_To_Cancel': str(policy.days_to_cancel),
                'Premium': str(policy.premium),
                'Earned_Taxes_Fees': str(earned_taxes_fees),
                'Financed_Taxes_Fees': str(financed_taxes_fees),
                'Return_Method': return_method,
                'Minimum_Earned_Premium_Percent': str(policy.minimum_earned_percent),
            }

            # Add the carrier details
            insurance_company = self.get_insurance_company(policy)

            if "SearchCode" in insurance_company:
                policy_data['Carrier_Code'] = insurance_company['SearchCode']
            else:
                policy_data['Carrier_Name'] = insurance_company['Name']
                if "Address" in insurance_company:
                    policy_data['Carrier_Address'] = insurance_company['Address']
                    policy_data['Carrier_City'] = insurance_company['City']
                    policy_data['Carrier_Region'] = insurance_company['Region']
                    policy_data['Carrier_Postal_Code'] = insurance_company['Postal_Code']
                    policy_data['Carrier_Country'] = insurance_company['Country']
            policy_data["Carrier_External_ID"] = insurance_company['id']
            
            if policy.policy_number:
                policy_data['Policy_Number'] = policy.policy_number
            else:
                policy_data['Policy_Number'] = "tba"

            if policy.intermediary and not policy.intermediary.uid == "0":
                
                provider_intermediary = self.get_intermediary(policy)
                
                if provider_intermediary:
                    policy_data['GA_Code'] = provider_intermediary['SearchCode']
                else:
                    policy_data['GA_Name'] = provider_intermediary['Name']
                    
                    if policy.intermediary.address:
                        policy_data['GA_Address'] = provider_intermediary['Address1']
                        policy_data['GA_City'] = provider_intermediary['City']
                        policy_data['GA_Regioin'] = provider_intermediary['State']
                        policy_data['GA_Postal_Code'] = provider_intermediary['Zip']
                        policy_data['GA_Country'] = "US"

            policies.append(PolicyDTO(**policy_data))
            broker_fee += policy.fees.broker_fee.amount
        
        policy_count = policies.__len__()
        policy_info = {
            "Policy_Count": str(policy_count),
            "Policy": policies
        }

        finance_broker_fee_approval = AgencyService(self.db).can_finance_broker_fee(self.finance_application.agency.uid)
        
        if finance_broker_fee_approval:
            terms_info = {
                "Financed_Broker_Fee": str(broker_fee)
            }
        else:
            terms_info = {
                "Earned_Broker_Fee": str(broker_fee)
            }
        
        quote_info = {
            'CustomerInfo': customer_info,
            'PolicyInfo': policy_info,
            'TermsInfo': terms_info,
        }
        
        quote_data = {
            'QuoteInfo': quote_info,
            'RequestOptions': {
                'ReturnQuoteInfo': True,
                'ReturnPFA': True,
            },
        }

        firstlink_data = {
            'Authentication': await self.get_auth_header(),
            'Data': quote_data
        }

        logger.debug(f"Quote Data First Link", extra={"quofirstlink_datate_data":firstlink_data})
        
        return FirstLinkRequestDTO(**firstlink_data)
    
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
        
        auth = await self.get_auth_header()

        return {
            "Request": {
                "Authentication": auth.dict(),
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
    
    async def get_quote_details(self, quote_number: str = None):
        """
        Gets the quote details for the given quote number from PBS.

        Args:
            quote_number (str): The quote number to retrieve details for.
        
        Returns:
            dict: A dictionary containing the quote details including down payment, payment amount, ...
        
        Raises:
            None.
        """

        quote = self.db.query(Quote).filter(Quote.external_identifiers.contains(f"'{quote_number}'")).first()
        
        if not quote:
            logger.error(f"No Quote found for Quote Number: {quote_number}")
            return None

        agency_cred = self.get_credential_by_quote(quote)
        
        headers = {
            "Content-Type": "text/plain",
        }
        
        request_data = f"""<Request>
                <Authentication>
                    <UserName>{agency_cred.username}</UserName>
                    <Password>{agency_cred.password}</Password>
                    <PortfolioCode>900</PortfolioCode>
                    <UserType>Entity</UserType>
                </Authentication>
                <Action>GetQuote</Action>
                <Data>
                    <QuoteNumber>{quote_number}</QuoteNumber>
                    <ReturnPFA>False</ReturnPFA>
                </Data>
            </Request>"""  
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=request_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS First Link Quote Details", extra={"response_text": response_text})
                        
                        quote_info_data = await self.process_quote_info_response(response_text, session)

                        if quote_info_data["Successful"]:
                            quote_data = quote_info_data["QuoteInfo"]
                            root = ET.fromstring(f"<QuoteInformation>{quote_data}</QuoteInformation>")
                            
                            return_data = {
                                'down_payment': float(root.find('DownPayment').text),
                                'payment_amount': float(root.find('InstallmentAmount').text),
                                'amount_financed': float(root.find('AmountFinanced').text),
                                'number_of_payments': int(root.find('NumberOfInstallments').text),
                            }
                            
                            return return_data
                        else:
                            return None
                    else:
                        response_text = await response.text()
                        logger.error("FAIL First Link Quote Details", extra={"response_text": response_text})

                        slack_message = f"Get Quote Details for quoteID: {quote_number} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Get Quote Details for quoteID: {quote_number} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
    
    async def process_quote_info_response(self, response, session):
        """
        Processes the response from the GetQuoteInfo request to extract the quote information.

        Args:
            response (str): The XML response from the FirstLink API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.
        
        Returns:
            dict: A dictionary containing the success status and the quote information.
        
        Raises:
            None.
        """

        # Decode HTML entities
        decoded_response = html.unescape(response)

        isSuccessful = True
        
        xml_content_success = re.search(r'<IsSuccessful>(.*)</IsSuccessful>', decoded_response, re.DOTALL)
        if xml_content_success:
            if xml_content_success.group(1).lower() == "false":
                logger.error(f"GetQuoteInfo failed: {decoded_response}")
                isSuccessful = False

                slack_message = f"FIRST - GetQuoteInfo failed. Response: {decoded_response}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        # Extract the actual XML content using a regular expression
        xml_content_match = re.search(r'<QuoteInformation>(.*)</QuoteInformation>', decoded_response, re.DOTALL)
        
        if xml_content_match:
            quote_result = xml_content_match.group(1)
        else:
            logger.error(f"GetQuoteInfo failed: {decoded_response}")
            isSuccessful = False
            quote_result = None

            slack_message = f"FIRST - Could not find the GetQuoteInfo content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        return {
            "Successful": isSuccessful,
            "QuoteInfo": quote_result
        }
    
    def check_payments(self, payments: list[Any], quote: Quote):
        """
        The account details endpoint returns a list of payments made on the account.
        This method checks if the payments exist in the ApplicationPayments table.
        If a payment does not exist, it will create a new ApplicationPayment record.

        Args:
            payments (str): The XML string containing the payments data.
            quote (Quote): The quote for which to check the payments.
        
        Returns:
            None.
        
        Raises:
            None.
        """
        
        application_id = quote.application_id
        quote_uid = quote.quote_uid
        
        try:
            for payment in payments:
                date = payment.get('DateEntered', '1/1/1970')
                payment_type = payment.get('Type', 'Unknown')
                source = payment.get('Source', 'Unknown')
                amount = float(payment.get('Amount', 0.0))

                if payment_type == 'Payment' and source == 'Borrower':
                    date_obj = datetime.strptime(date, "%m/%d/%Y")

                    payment_found = self.db.query(ApplicationPayment).filter(
                        ApplicationPayment.application_id == application_id,
                        ApplicationPayment.quote_uid == quote_uid,
                        func.date(ApplicationPayment.created_at) == date_obj.date(),
                        ApplicationPayment.payment_amount == amount,
                        ApplicationPayment.deleted_at == None
                    ). first()

                    if not payment_found:
                        # Add payment to ApplicationPayments table
                        application_payment = ApplicationPayment(
                            application_id=application_id,
                            quote_uid=quote_uid,
                            payment_method="other",
                            payment_type="monthly_payment",
                            created_at=datetime.strptime(date, "%m/%d/%Y").date(),
                            payment_amount=amount,
                            fees=0.0,
                            payment_status="Processed"
                        )
                        self.db.add(application_payment)
                        self.db.commit()

                        slack_message = f"FIRST - Payment automatically added for Application ID {application_id} on date {date} for ${amount}"
                        self.slack_util.send_message(slack_message, "#portal-accepted-quotes")
                        
                    else:
                        logger.info(f"Payment already exists for application {application_id} on Date: {date}, Amount: {amount}")

        except ET.ParseError as e:
            logger.error(f"Error parsing payments XML: {e}")
        except Exception as e:
            logger.error(f"An unexpected error occurred while processing payments: {e}")
    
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

        Args:
            other_info_xml (str): XML string containing OtherInfo data.
            field_name (str): The XML tag name to extract the value from.

        Returns:
            Optional[str]: The text content of the specified field, or None if not found.

        Raises:
            None.
        """

        try:
            if not other_info_xml:
                logger.warning("Warning: Empty OtherInfo XML string provided.")
                return None

            wrapped_other_info_xml = f'<OtherInfoInner>{other_info_xml}</OtherInfoInner>'
            # Parse the OtherInfo XML string
            root = etree.fromstring(wrapped_other_info_xml.encode('utf-8'))
            
            # Use XPath to find the specified field element
            xpath_expression = f'//{field_name}'
            elements = root.xpath(xpath_expression)

            if elements and elements[0].text:
                extracted_value = elements[0].text.strip()
                return extracted_value
            else:
                logger.warning(f"Field '{field_name}' not found in OtherInfo XML.")
                return None

        except etree.XMLSyntaxError as e:
            logger.error(f"Error parsing OtherInfo XML: {e}")
            return None
        except Exception as e:
            logger.error(f"An unexpected error occurred while extracting field '{field_name}': {e}")
            return None