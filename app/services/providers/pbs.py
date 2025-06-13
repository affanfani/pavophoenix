import ast
from datetime import datetime
import decimal
import os
import aiohttp
import base64
import xml.etree.ElementTree as ET
import html
import re

from sqlalchemy import func
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Optional
from lxml import etree

from app.models.application.application import Application
from app.models.application.application_payment import ApplicationPayment
from app.schemas.finance_application import QuoteDTO as FAQuoteDTO
from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.provider.pbs import (
    PBSRequestDTO,
    AuthenticationDTO,
    PolicyDTO,
)

from app.models.provider.provider import Provider
from app.models.application.quote import Quote

from app.services.agency import AgencyService
from app.services.finance_application import FinanceApplicationService
from app.services.providers.provider_contract import ProviderContract

from app.utils.exceptions import InternalException
from app.utils.slack import Slack
from app.models.provider.provider_agency import ProviderAgency

from app.core.log import logger

class PBSService(ProviderContract):

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = "https://www.pbsnetaccess.com/ExternalServices/WS/Common/AccountServices.svc/Soap"
        self.rest_url = "https://www.pbsnetaccess.com/ExternalServices/WS/Common/AccountServices.svc/Rest/PBSAPI"
        self.quote_id = None
        
    async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None) -> FAQuoteDTO:
        """
        Creates a quote for the given finance application.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to create a quote.
            endorsement_uid (str, optional): The UID of the endorsement if applicable.

        Returns:
            FAQuoteDTO: The quote data for the created quote.
        """
        
        self.finance_application = finance_application

        # Fetch the credentials for the agency
        credentials = await self.get_auth_header()
        
        # If no credentials are found, return None
        if credentials is None:
            slack_message = f"Create Quote failed: No credentials found for agency {self.finance_application.agency.name} and provider {self.provider.provider_uid}."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None
        
        quote_request_body_data = await self.generate_body_data()

        # The request body data needs to be base64 encoded
        request_body_data = self.add_base64_encoding(quote_request_body_data)
        
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
            "SOAPAction": "http://tempuri.org/IAccountServices/ImportQuote",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=request_body_data, headers=headers) as response:
                if response.status == 200:
                    response_text = await response.text()
                    logger.info("SUCCESS PBS create quote", extra={"response_text": response_text})
                    
                    quote_data = await self.process_quote_response(response_text, session)           
                    
                    if quote_data is None:     
                            return None
                    
                    return FAQuoteDTO(**quote_data)
                else:
                    response_text = await response.text()
                    logger.error("FAIL PBS create quote", extra={"response_text": response_text})
                    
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
        return None
        
        if not quote_id:
            raise InternalException("No Quote UID found")
        
        self.quote_id = int(quote_id)

        # create finance application object
        quote = self.db.query(Quote).filter(Quote.quote_id == self.quote_id).first()
        application_id = quote.application_id
        fa_service = FinanceApplicationService(self.db, application_id)
        self.finance_application = fa_service.create()

        headers = {
            "Content-Type": "text/plain",
        }

        quote_body_data = await self.generate_body_data(method='GetQuoteByID')

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS PBS refresh quote", extra={"response_text": response_text})
                        quote_data = await self.process_quote_response(response_text, session)

                        if quote_data is None:     
                            return None
                        
                        return FAQuoteDTO(**quote_data)
                    else:
                        response_text = await response.text()
                        logger.error("FAIL PBS refresh quote", extra={"response_text": response_text})
                        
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

        In case of PBS, we will retrieve the payment URL using the ESubmit action.
        Payments for PBS quotes are currently not handled through PAVO, but directly through PBS.

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to get the payment URL.
            quote_id (str): The ID of the quote to refresh.

        Returns:
            str: The payment URL for the quote.

        Raises:
            InternalException: If no quote ID is provided.
        """
        
        self.finance_application = finance_application

        if not quote_id:
            raise InternalException("No Quote ID found")
        
        self.quote_id = int(quote_id)
        
        headers = {
            "Content-Type": "text/plain",
        }
        
        body_data = await self.generate_esubmit_body_data(quote_id)

        url = "https://www.pbsnetaccess.com/ExternalServices/WS/Common/AccountServices.svc/Rest/PBSAPI"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, data=body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS PBS payment URL", extra={"response_text": response_text})
                        
                        esubmit_data = await self.process_esubmit_response(response_text, session)

                        if esubmit_data["Successful"]:
                            return esubmit_data["ESignURL"]
                        else:
                            return None
                    else:
                        response_text = await response.text()
                        logger.error("FAIL PBS payment URL", extra={"response_text": response_text})
                        
                        slack_message = f"Get Payment URL for quoteID: {quote_id} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        
                        return None
                    
        except Exception as e:
            slack_message = f"Get Payment URL for quoteID: {quote_id} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
    
    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0):
        """
        Dummy method.  We do not have to process the quote in PBS.
        """

        return {
            "IsSuccessful": False
        }
    
    async def process_quote_response(self, response, session):
        """
        Processes the response from the quote request endpoint, so it can be used to create or refresh the quote.

        Args:
            response (str): The XML response from the Finance Pro API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.

        Returns:
            dict: The quote data extracted from the response.

        Raises:
            None.
        """
       
        decoded_response = html.unescape(response)

        # Extract the actual XML content using a regular expression
        xml_content_match = re.search(r'<ImportQuoteResult>(.*)</ImportQuoteResult>', decoded_response, re.DOTALL)
        if xml_content_match:
            import_quote_result = xml_content_match.group(1)
        else:
            slack_message = f"PBS - Could not find the ImportQuoteResult content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None
        
        # Decode the inner XML entities
        inner_xml = html.unescape(import_quote_result)

        # Parse the inner XML
        inner_root = ET.fromstring(inner_xml)
        
        # Extract desired fields
        quote_information = inner_root.find('.//QuoteInformation')

        other_info_element = quote_information.find('OtherInfo')

        if other_info_element is not None:
            # Serialize child elements to string
            quote_other_info = ''.join([etree.tostring(child, encoding='unicode') for child in other_info_element])
        else:
            quote_other_info = None
        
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

        # Extract the PFA field
        # The actual PFA document is Base64 encoded within the XML response
        pfa_element = inner_root.find('.//PFA')
        pfa_base64 = pfa_element.text if pfa_element is not None else None

        # Decode the Base64 PFA content to binary
        if pfa_base64:
            pfa_binary = base64.b64decode(pfa_base64)
        else:
            pfa_binary = None
            slack_message = f"PBS - PFA content is missing."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        quote_data['pfa_binary'] = pfa_binary

        return quote_data
    
    async def process_esubmit_response(self, response, session):
        """
        Processes the response from the esubmit request endpoint, which in this case returns the payment URL.

        Args:
            response (str): The XML response from the Finance Pro API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.

        Returns:
            dict: A dictionary containing the success status and the ESign URL if successful.

        Raises:
            None.
        """
        
        decoded_response = html.unescape(response)

        is_successful = True
        
        xml_content_success = re.search(r'<IsSuccessful>(.*)</IsSuccessful>', decoded_response, re.DOTALL)
        if xml_content_success:
            if xml_content_success.group(1).lower() == "false":
                is_successful = False
                esignurl_result = None
        
                slack_message = f"PBS - ESubmit failed. Response: {decoded_response}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

        # Extract the actual XML content using a regular expression
        xml_content_match = re.search(r'<ESignUrl>(.*)</ESignUrl>', decoded_response, re.DOTALL)
        if xml_content_match:
            esignurl_result = xml_content_match.group(1)
        else:
            is_successful = False
            esignurl_result = None
        
            slack_message = f"PBS - Could not find the ESignUrl content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        return {
            "Successful": is_successful,
            "ESignURL": esignurl_result
        }
    
    async def process_response(self, response, session, method: str = 'QuoteInfo'):
        """
        Processes the response from the API.

        Args:
            response (str): The XML response from the Finance Pro API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.
            method (str): The method used for the request, e.g., 'QuoteInfo' or 'GetAccountSummary'.

        Returns:
            dict: A dictionary containing the success status and the return data if successful.

        Raises:
            None.
        """

        # Decode HTML entities
        decoded_response = html.unescape(response)

        is_successful = True
        
        xml_content_success = re.search(r'<IsSuccessful>(.*)</IsSuccessful>', decoded_response, re.DOTALL)
        if xml_content_success:
            if xml_content_success.group(1).lower() == "false":
                is_successful = False
                slack_message = f"PBS - {method} failed. Response: {decoded_response}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        # Extract the actual XML content using a regular expression
        if method == 'QuoteInfo':
            xml_content_match = re.search(r'<QuoteInformation>(.*)</QuoteInformation>', decoded_response, re.DOTALL)
        else:
            xml_content_match = re.search(r'<Account>(.*)</Account>', decoded_response, re.DOTALL)
        
        if xml_content_match:
            data_result = xml_content_match.group(1)
        else:
            is_successful = False
            data_result = None
            
            slack_message = f"PBS - Could not find the {method} content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        return {
            "Successful": is_successful,
            "Data": data_result
        }
    
    async def generate_body_data(self, method: str = 'QuoteInfo'):
        """
        Generates the XML body data for the request to the PBS API.

        Args:
            method (str): The method to be used for the request, e.g., 'QuoteInfo'.

        Returns:
            str: The XML body data for the request.

        Raises:
            None.
        """

        if method == 'QuoteInfo':
            quote = await self.generate_quote_data()
        
            xml_body_data = self.create_request_xml(quote)
        
        return xml_body_data
    
    async def generate_esubmit_body_data(self, quote_id: str):
        """
        Generates the XML body data for the E-Submit request to the PBS API.

        Args:
            quote_id (str): The ID of the quote for which to generate the E-Submit request.

        Returns:
            str: The XML body data for the request.

        Raises:
            None.
        """
        
        quote = self.db.query(Quote).filter(Quote.quote_id == quote_id).first()
        application_id = quote.application_id

        application = self.db.query(Application).filter(Application.id == application_id).first()
        
        authentication_data = await self.get_auth_header()

        external_identifiers = ast.literal_eval(quote.external_identifiers)

        xml_body_data = f'''
            <Request>
                <Authentication>
                    <UserName>{authentication_data.UserName}</UserName>
                    <Password>{authentication_data.Password}</Password>
                    <PortfolioCode>{authentication_data.PortfolioCode}</PortfolioCode>
                    <UserType>{authentication_data.UserType}</UserType>
                </Authentication>
                <Action>ESubmit</Action>
                <Data>
                    <ESubmit>
                        <QuoteNumber>{external_identifiers.get("QuoteNumber")}</QuoteNumber>
                        <AgentEmail>{application.broker_email}</AgentEmail>
                        <InsuredEmail>{application.insured_signature_email}</InsuredEmail>
                        <AdditionalEmail></AdditionalEmail>
                        <ReturnEsignURL>true</ReturnEsignURL>
                    </ESubmit>
                </Data>
            </Request>
        '''

        return xml_body_data
    
    async def get_auth_header(self):
        """
        Generates the authentication header for the request to PBS.
        For PBS, the username and password are retrieved from the agency credentials stored in the database.

        Args:
            None.

        Returns:
            AuthenticationDTO: An object containing the authentication details required for the request.

        Raises:
            None.
        """
        
        agency_cred = self.get_credential()
        
        if agency_cred is None:
            return None
        
        auth_header_data = {
                'UserName': agency_cred.username,
                'Password': agency_cred.password,
                'PortfolioCode': os.environ.get(
                                    f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper()
                                ),
                'UserType': 'Entity'
            }
            
        return AuthenticationDTO (**auth_header_data)
        
    def sanitize_provider_short_name(self, short_name):
        # Replace non-alphanumeric characters with underscores
        sanitized = re.sub(r'\W+', '_', short_name)
        
        return sanitized.upper()
    
    def get_credential(self):
        """
        Retrieves the authentication credentials for the agency associated with the finance application.

        Args:
            None.

        Returns:
            ProviderAgency: The credentials for the agency associated with the finance application.

        Raises:
            None.
        """
        
        credentials = (
            self.db.query(ProviderAgency)
            .filter(
                ProviderAgency.agency_uid == self.finance_application.agency.uid,
                ProviderAgency.provider_uid == self.provider.provider_uid
                ).first()
            )
        return credentials
    
    def get_credential_by_quote(self, quote: Quote):
        """
        Retrieves the authentication credentials for the agency associated with the finance application, based on a given quote.

        Args:
            Quote: The quote for which to retrieve the credentials.

        Returns:
            ProviderAgency: The credentials for the agency associated with the finance application.

        Raises:
            None.
        """

        application = self.db.query(Application).filter(Application.id == quote.application_id).first()

        agency_uid = application.agency_uid if application else None
        provider_uid = quote.provider_uid if quote else None
        
        credentials = (
            self.db.query(ProviderAgency)
            .filter(
                ProviderAgency.agency_uid == agency_uid,
                ProviderAgency.provider_uid == provider_uid
                ).first()
        )
        
        return credentials
    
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

            # Add policy number if available, otherwise set to "tba"
            if policy.policy_number:
                policy_data['Policy_Number'] = policy.policy_number
            else:
                policy_data['Policy_Number'] = "tba"

            # Get the intermediary details if available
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

        pbs_data = {
            'Authentication': await self.get_auth_header(),
            'Data': quote_data
        }

        logger.debug("Quote Data PBS", extra={"quote_data":quote_data})
        
        return PBSRequestDTO(**pbs_data)

    def add_base64_encoding(self, xml_data: str) -> str:
        """
        The actual data for the request needs to be base64 encoded before sending it to PBS.

        Args:
            xml_data (str): The XML data to be base64 encoded.

        Returns:
            str: The XML data wrapped in a SOAP envelope with the base64 encoded content.

        Raises:
            None.
        """

        xml_bytes = xml_data.encode('utf-8')
        base64_bytes = base64.b64encode(xml_bytes)
        base64_string = base64_bytes.decode('utf-8')
        
        return f'''
            <s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
                <s:Body>
                    <ImportQuote xmlns="http://tempuri.org/">
                        <data>
                            {base64_string}
                        </data>
                    </ImportQuote>
                </s:Body>
            </s:Envelope>
        '''

    async def get_account_details(self, account_number: str = None):
        """
        Gets the account details for the given account number from PBS.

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
            "Content-Type": "text/plain",
        }
        
        request_data = f"""<Request>
                <Authentication>
                    <UserName>{agency_cred.username}</UserName>
                    <Password>{agency_cred.password}</Password>
                    <PortfolioCode>{os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper())}</PortfolioCode>
                    <UserType>Entity</UserType>
                </Authentication>
                <Action>GetAccountSummary</Action>
                <Data>
                    <AccountNumber>{account_number}</AccountNumber>
                </Data>
            </Request>"""  
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.rest_url, data=request_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS PBS Account Details", extra={"response_text": response_text})
                        
                        account_summary_data = await self.process_response(response_text, session, "GetAccountSummary")

                        if account_summary_data["Successful"]:
                            account_data = account_summary_data["Data"]
                            root = ET.fromstring(f"<Account>{account_data}</Account>")
                            
                            current_amount_due = float(root.find('CurrentAmountDue').text)
                            if current_amount_due == 0:
                                current_amount_due = float(root.find('InstallmentAmount').text)

                            # The response data also contains payment history, which we can use to check for payments in our system
                            self.check_payments(root.find('Payments'), quote)
                            
                            return_data = {
                                'quote_id': None,
                                'payment_amount': float(root.find('InstallmentAmount').text),
                                'next_payment_due_date': datetime.strptime(root.find('NextDueDate').text, "%m/%d/%Y").date(),
                                'current_amount_due': current_amount_due,
                                'late_fee': float(0.0),
                                'cancellation_fee': float(0.0),
                            }
                            
                            return return_data
                        else:
                            return None
                        
                    else:
                        response_text = await response.text()
                        logger.error("FAIL PBS Account Details", extra={"response_text": response_text})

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
                    <PortfolioCode>{os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper())}</PortfolioCode>
                    <UserType>Entity</UserType>
                </Authentication>
                <Action>GetQuoteInfo</Action>
                <Data>
                    <QuoteNumber>{quote_number}</QuoteNumber>
                    <ReturnPFA>False</ReturnPFA>
                    <ReturnQuoteInfo>true</ReturnQuoteInfo>
                </Data>
            </Request>"""  
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.rest_url, data=request_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info("SUCCESS PBS Quote Details", extra={"response_text": response_text})
                        
                        quote_info_data = await self.process_response(response_text, session, "QuoteInfo")

                        if quote_info_data["Successful"]:
                            quote_data = quote_info_data["Data"]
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
                        logger.error("FAIL PBS Quote Details", extra={"response_text": response_text})

                        slack_message = f"Get Quote Details for quoteID: {quote_number} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Get Quote Details for quoteID: {quote_number} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
      
    def check_payments(self, payments: str, quote: Quote):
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
            # Parse the payments XML string
            root = payments

            # Iterate through each Payment element
            for payment in root.findall('Payment'):
                date = payment.find('Date').text
                payment_type = payment.find('Type').text
                amount = float(payment.find('Amount').text)

                if payment_type == 'Payment':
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

                        slack_message = f"PBS - Payment automatically added for Application ID {application_id} on date {date} for ${amount}"
                        self.slack_util.send_message(slack_message, "#portal-accepted-quotes")
                        
                    else:
                        logger.info(f"Payment already exists for application {application_id} on Date: {date}, Amount: {amount}")
        
        except ET.ParseError as e:
            logger.error(f"Error parsing payments XML: {e}")

        except Exception as e:
            logger.error(f"An unexpected error occurred while processing payments: {e}")
    
    # Methods to create the XML data
    # ========================================
    
    def create_request_xml(self, request: BaseModel) -> str:
        root = self.create_xml_element('Request')
        
        auth = self.create_xml_element('Authentication')
        username = self.create_xml_element('UserName', text=request.Authentication.UserName)
        auth.append(username)
        password = self.create_xml_element('Password', text=request.Authentication.Password)
        auth.append(password)
        portfolio_code = self.create_xml_element('PortfolioCode', text=request.Authentication.PortfolioCode)
        auth.append(portfolio_code)
        user_type = self.create_xml_element('UserType', text=request.Authentication.UserType)
        auth.append(user_type)
        root.append(auth)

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
                else:
                    root.set(tag, "")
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