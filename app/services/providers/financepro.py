from datetime import datetime
import decimal
import json
import os
import asyncio
import aiohttp
import requests
import time

from sqlalchemy.orm import Session, joinedload
from pydantic import BaseModel
from typing import Any, Optional
from lxml import etree
from lxml.etree import QName
from decimal import Decimal

from app.models.application.application import Application
from app.models.provider.provider_agency import ProviderAgency
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.schemas.finance_application import QuoteDTO as FAQuoteDTO
from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.provider.financepro import (
    AuthHeaderDTO, 
    QuoteDTO,
    PolicyDTO,
    ArrayOfPolicyDTO,
    QuoteIDDTO
)

from app.models.provider.provider import Provider
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness
from app.models.provider.provider_carrier import ProviderCarrier
from app.models.application.quote import Quote
from app.models.application.endorsement import Endorsement
from app.models.application.endorsement_policy import EndorsementPolicy
from app.models.application.endorsement_policy_fee import EndorsementPolicyFee
from app.models.application.policy import Policy


from app.services.providers.provider_contract import ProviderContract
from app.services.providers.financepro_api import FinanceProAPI

from app.utils.constants import Constants
from app.utils.exceptions import GeneralException, InternalException
from app.utils.slack import Slack

from app.core.log import logger

class FinanceProService(ProviderContract):

    namespaces = {
        'soap': 'http://www.w3.org/2003/05/soap-envelope',
        'xsi': 'http://www.w3.org/2001/XMLSchema-instance',
        'xsd': 'http://www.w3.org/2001/XMLSchema',
        'ns': 'http://www.financepro.com/financepro/WebServices/'
    }

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        logger.info(f"Initializing FinanceProService for provider: {provider.short_name if provider else 'Unknown'}", extra={"start_time": time.time()})
    
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"
        self.quote_id = None
        self.api = None
        self.endorsement_uid = None
    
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
        logger.info(f"Creating quote for FinancePro provider: {self.provider.short_name}")

        self.endorsement_uid = endorsement_uid
        self.finance_application = finance_application
        
        # if quote is for an endorsement, we get the account number from the original accepted quote
        # then we create a quote for this endorsement
        if self.endorsement_uid:
            accepted_quote = self.db.query(Quote).filter(
                Quote.application_id == finance_application.application_id,
                Quote.status == "accepted",
                Quote.endorsement_uid.is_(None),
                Quote.deleted_at.is_(None)
            ).first()

            external_identifiers = accepted_quote.external_identifiers
            external_identifiers = external_identifiers.replace("'", "\"")
            external_identifiers = json.loads(external_identifiers)
            
            account_number = external_identifiers.get("AccountNumber")
            self.api = FinanceProAPI(self.provider.short_name, account_number)
            return await self.create_endorsement_quote()
        
        # Regular quote creation (not an endorsement)
        quote_request_body_data = await self.generate_body_data()
        
        logger.info(f"Quote Request Body Data for {self.provider.short_name}")
        logger.info(quote_request_body_data)
        
        headers = self.get_headers()

        response = await self.create_quote_request(quote_request_body_data, headers)

        return response
    
    async def create_endorsement_quote(self) -> FAQuoteDTO:
        """
        Creates a quote for an endorsement to an existing account in Finance Pro.

        Args:
            None.  We already added the account number to the API instance during initialization.

        Returns:
            FAQuoteDTO: The quote data for the endorsement quote.

        Raises:
            None
        """

        quote_request_body_data = await self.generate_endorsement_body_data()
        logger.debug(f"Endorsement Quote Request Body Data for {self.provider.short_name}")
        logger.debug(quote_request_body_data)
        
        headers = self.api.generate_auth_headers()
        response = self.api.submit_quote(quote_request_body_data, headers)
        logger.debug(f"Endorsement Quote Response for {self.provider.short_name}")
        logger.debug(response)
        
        return await self.process_endorsement_quote_response(response)
        

    async def process_endorsement_quote_response(self, response_data) -> FAQuoteDTO:
        """
        Processes the response data from the endorsement quote request.

        Args:
            response_data (dict): The response data from the endorsement quote request.

        Returns:
            FAQuoteDTO: The quote data for the endorsement quote.

        Raises:
            None
        """

        self.quote_id = str(response_data.get('id'))
        
        first_payment_due = datetime.strptime(response_data.get('firstPaymentDue'), "%m/%d/%Y %I:%M:%S %p")     
        
        quote_terms = {
            'due_at_signing': response_data.get('downPayment'),
            'amount_financed': response_data.get('amountFinanced'),
            'number_of_payments': response_data.get('numberOfPayments'),
            'payment_amount': response_data.get('paymentAmount'),
            'first_payment_due': first_payment_due.strftime("%Y-%m-%dT%H:%M:%S"),
            'effective_apr': response_data.get('effectiveAPR'),
            'interest_rate': response_data.get('interestRate'),
            'finance_charge': response_data.get('financeCharge'),
        }

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': response_data.get('quoteNumber'),   
            'quote_id': self.quote_id,
            'quote_terms': quote_terms,
            'external_identifiers': {
                'importId': "",
                'QuoteNumber': response_data.get('quoteNumber'),
            }
        }
        
        # Get the Quote PFA agreement URL
        quote_data['quote_url'] = await self.get_quote_agreement_url(self.quote_id)
        
        logger.debug(f"Endorsement Quote Data for {self.provider.short_name}", extra={"quote_data": quote_data})

        return FAQuoteDTO(**quote_data)

    async def create_quote_request(self, body_data, headers):
        """
        Actual request to create a quote in Finance Pro.

        Args:
            body_data (str): The XML body data for the quote request.
            headers (dict): The headers for the request.

        Returns:
            FAQuoteDTO: The quote data for the endorsement quote.
            None if the request fails.  This means we will not be able to create a quote for this provider.

        Raises:
            None
        """

        logger.info(f"Creating quote request for provider: {self.provider.short_name}")
        logger.info(headers)
        logger.info(body_data)
        
        try:
            logger.info(f"Sending request to {self.url} for provider: {self.provider.short_name}")
            async with aiohttp.ClientSession() as session:
                logger.info(f"Sending POST request to {self.url} for provider: {self.provider.short_name}")
                async with session.post(self.url, data=body_data, headers=headers) as response:
                    logger.info(f"Response for {self.provider.short_name}")
                    if response.status == 200:
                        logger.info(f"Response Status for {self.provider.short_name}: {response.status}")
                        response_text = await response.text()
                        logger.info(f"SUCCESS {self.provider.short_name}", extra={"response_text": response_text})
                        
                        quote_data = await self.process_quote_response(response_text, session)   
                        logger.info(f"Quote Data for {self.provider.short_name}", extra={"quote_data": quote_data})       
                        
                        if quote_data is None:     
                            return None
                        
                        return FAQuoteDTO(**quote_data)
                    else:
                        logger.info(f"Response for {self.provider.short_name} not 200")
                        response_text = await response.text()
                        logger.info(f"FAILED {self.provider.short_name}", extra={"response_text": response_text})
                        slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            logger.info(f"Exception while creating quote for provider: {self.provider.short_name}", extra={"exception": str(e)})
            slack_message = f"Create Quote for provider: {self.provider.short_name} failed with exception: {e}"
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
        
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
        }
        quote_body_data = await self.generate_body_data(method='GetQuoteByID')
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        logger.info(f"SUCCESS {self.provider.short_name}", extra={"response_text": response_text})

                        quote_data = await self.process_quote_response(response_text, session)
                        logger.info(f"Quote Data for {self.provider.short_name}", extra={"quote_data": quote_data})
                        
                        if quote_data is None:  
                            return None
                        
                        # Since this is a refresh, we do not have to update the external identifiers
                        quote_data.pop('external_identifiers')

                        return FAQuoteDTO(**quote_data)
                    else:
                        response_text = await response.text()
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

        In case of Finance Pro, we will return the PAVO payment url

        Args:
            finance_application (FinanceApplicationDTO): The finance application for which to get the payment URL.
            quote_id (str): The ID of the quote to refresh.

        Returns:
            str: The payment URL for the quote.
        """
        
        self.finance_application = finance_application
        application = self.db.query(Application).filter(Application.id == self.finance_application.application_id).first()
        
        return f"{os.environ.get("PORTAL_URL")}insured/dashboard/{application.application_uid}"
    
    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0):
        """
        Dummy method.  We do not have to process the quote in Finance Pro.
        """

        return {
            "IsSuccessful": False
        }
    
    async def process_quote_response(self, response, session):
        """
        Processes the response from the Finance Pro API so it can be used to create or refresh the quote.

        Args:
            response (str): The XML response from the Finance Pro API.
            session (aiohttp.ClientSession): The aiohttp session used for the request.

        Returns:
            dict: The quote data extracted from the response.

        Raises:
            None.
        """
        
        # Convert the string to bytes
        xml_response_bytes = response.encode('utf-8')

        # Parse the XML response
        root = etree.fromstring(xml_response_bytes)

        # Extract data
        self.quote_id = root.xpath('//ns:QuoteID/text()', namespaces=self.namespaces)[0]
                    
        quote = root.xpath('//ns:Quote', namespaces=self.namespaces)[0]
        quote_terms = {
            'due_at_signing': quote.xpath('ns:DownPayment/text()', namespaces=self.namespaces)[0],
            'amount_financed': quote.xpath('ns:AmountFinanced/text()', namespaces=self.namespaces)[0],
            'number_of_payments': quote.xpath('ns:NumberOfPayments/text()', namespaces=self.namespaces)[0],
            'payment_amount': quote.xpath('ns:PaymentAmount/text()', namespaces=self.namespaces)[0],
            'first_payment_due': quote.xpath('ns:FirstPaymentDue/text()', namespaces=self.namespaces)[0],
            'effective_apr': quote.xpath('ns:EffectiveAPR/text()', namespaces=self.namespaces)[0],
            'interest_rate': quote.xpath('ns:InterestRate/text()', namespaces=self.namespaces)[0],
            'finance_charge': quote.xpath('ns:FinanceCharge/text()', namespaces=self.namespaces)[0],
        }

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': quote.xpath('ns:QuoteNumber/text()', namespaces=self.namespaces)[0],
            'quote_id': self.quote_id,
            'quote_terms': quote_terms,
            'external_identifiers': {
                'importId': root.xpath('//ns:ImportID/text()', namespaces=self.namespaces)[0],
                'QuoteNumber': quote.xpath('ns:QuoteNumber/text()', namespaces=self.namespaces)[0],
            }
        }

        quote_data['quote_url'] = await self.get_quote_agreement_url(self.quote_id)

        return quote_data
    
    async def get_quote_agreement_url(self, quote_id: str) -> str:
        """
        In FinancePro the PFA URL is not part of the quote response.
        We have to retrieve it through a separate request using the quote ID.

        Args:
            quote_id (str): The ID of the quote for which to get the agreement URL.

        Returns:
            str: The agreement URL for the quote.
            None if the request fails or the URL cannot be found.

        Raises:
            None.
        """

        headers = {
            "Content-Type": "text/xml; charset=utf-8",
        }

        if self.quote_id is None:
            self.quote_id = quote_id

        agreement_url_body_data = await self.generate_body_data(method='GetQuoteAgreementURL')
        
        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=agreement_url_body_data, headers=headers) as agreement_response:
                if agreement_response.status == 200:
                    agreement_response_text = await agreement_response.text()
                    xml_response_bytes = agreement_response_text.encode('utf-8')
                    agreement_root = etree.fromstring(xml_response_bytes)

                    return agreement_root.xpath('//ns:GetQuoteAgreementURLResult/text()', namespaces=self.namespaces)[0]
        
        return None
    
    

    async def generate_body_data(self, method: str = 'SubmitQuote'):
        """
        Generates the XML body data for the request to Finance Pro based on the method specified.

        Different methods will generate different XML structures.
        - SubmitQuote: Generates the body data for submitting a new quote request.
        - GetQuoteAgreementURL: Generates the body data to retrieve the agreement URL for a quote.
        - GetQuoteByID: Generates the body data to retrieve quote data by its ID.

        Args:
            method (str): The method for which to generate the body data.

        Returns:
            str: The XML body data for the specified method.

        Raises:
            None.
        """

        auth_header = await self.get_auth_header()

        if method == 'SubmitQuote':
            quote = await self.generate_quote_data()

            xml_body_data = self.create_xml(auth_header, quote, "SubmitQuote")
        elif method == 'GetQuoteAgreementURL':
            get_quote_agreement_url = self.generate_quote_id_data()

            xml_body_data = self.create_xml(auth_header, get_quote_agreement_url, "GetQuoteAgreementURL")
        elif method == 'GetQuoteByID':
            get_quote = self.generate_quote_id_data()

            xml_body_data = self.create_xml(auth_header, get_quote, "GetQuoteByID")

        logger.info(f"Generated XML Body Data for {self.provider.short_name}", extra={"xml_body_data": xml_body_data})

        return xml_body_data

    async def get_auth_header(self):
        """
        Generates the authentication header for the request to Finance Pro.
        For Finance Pro, the authentication is at PAVO level.  So we have 1 set of credentials per provider for all quote requests.

        Args:
            None.

        Returns:
            AuthHeaderDTO: The authentication header data.

        Raises:
            None.
        """
        
        login = {
            'LoginName': self.get_credential('login_name'),
        }
        if self.get_credential('login_password') != 'SKIP':
            login['LoginPassword'] = self.get_credential('login_password')

        auth_header_data = {
            'Key': self.get_credential('key'),
            'Login': login,
            'LogImport': True
        }
        
        return AuthHeaderDTO (**auth_header_data)

    def get_credential(self, credential_name: str):
        
        credential = os.environ.get(
            f"PROVIDERS_{self.provider.short_name}_{credential_name}".upper()
        )

        return credential

    async def generate_quote_data(self):
        """
        Generates the quote data for the Finance Pro provider based on the finance application and provider details.

        Args:
            None.

        Returns:
            QuoteDTO: The quote data needed to generate a quote through Finance Pro.

        Raises:
            None.
        """
        
        provider_reference = json.loads(self.provider.references)
        
        # Check if we have an reference for the agency
        # If we do, we will use it as the SearchCode for the agency.
        # If not, we will use the agency details from the finance application.

        provider_agency = self.db.query(ProviderAgency).filter(
            ProviderAgency.agency_uid == self.finance_application.agency.uid,
            ProviderAgency.provider_uid == self.provider.provider_uid
        ).first()

        if provider_agency and provider_agency.reference != '':
            agency = {
                'SearchCode': provider_agency.reference,
            }
        else:
            agency = {
                'Name': self.finance_application.agency.name,
                'ContactName': self.finance_application.agency.contact.name,
                'Address1': self.finance_application.agency.address.address1,
                'Address2': self.finance_application.agency.address.address2,
                'City': self.finance_application.agency.address.city,
                'State': self.finance_application.agency.address.state,
                'Zip': self.finance_application.agency.address.zip,
                'Phone': self.finance_application.agency.contact.phone,
                'Email': self.finance_application.agency.contact.email,
                'OwnerSearchCode':provider_reference.get("OwnerSearchCode"),
            }
        
        logger.debug(f"Agency Data for {self.provider.short_name}", extra={"agency_data": agency})
        
        insured = {
            'Name': self.finance_application.insured.name,
            'ContactName': self.finance_application.insured.contact.name,
            'Address1': self.finance_application.insured.business_address.address1,
            'Address2': self.finance_application.insured.business_address.address2,
            'City': self.finance_application.insured.business_address.city,
            'State': self.finance_application.insured.business_address.state,
            'Zip': self.finance_application.insured.business_address.zip,
            'Phone': self.finance_application.insured.contact.phone,
            'Email': self.finance_application.insured.contact.email,
            'UseRiskAddress': True,
            'RiskAddress1': self.finance_application.insured.business_address.address1,
            'RiskAddress2': self.finance_application.insured.business_address.address2,
            'RiskCity': self.finance_application.insured.business_address.city,
            'RiskState': self.finance_application.insured.business_address.state,
            'RiskZip': self.finance_application.insured.business_address.zip,
        }

        logger.debug(f"Insured Data for {self.provider.short_name}", extra={"insured_data": insured})

        policies = []
        
        # These variables will be used to create a new policy for the broker fee if the provider agency has approval to finance their broker fees.
        new_policy_total_premium = Decimal('0.0')
        new_effective_date = None
        new_expiration_date = None
        
        for policy in self.finance_application.policies:
            
            policy_data = {
                'ReferenceNumber': policy.uid,
                'InceptionDate': policy.effective_date,
                'ExpirationDate': policy.expiration_date,
                'PolicyNumber': policy.policy_number,
                'CoverageType': self.get_coverage_name(policy),
                'GrossPremium': policy.premium,
                'MinEarnedPercent': policy.minimum_earned_percent,
                'PolicyFee': policy.fees.policy_fee.amount,
                'PolicyTerm': policy.policy_term,
                'TaxStampFee': policy.fees.tax_stamp_fee.amount,
                'BrokerFee': policy.fees.broker_fee.amount,
                'ShortRate': False if policy.has_short_rate_terms is None else policy.has_short_rate_terms,
                'PUCFilings': False if policy.has_filings is None else policy.has_filings,
                'Auditable': False if policy.auditable_policy is None else policy.auditable_policy,
                'InsuranceCompany': self.get_insurance_company(policy),
            }
            
            # If the agency has approval to finance their broker fees, we start creating the data for the extra policy that will be created for the broker fee.
            if provider_agency and provider_agency.finance_broker_fee_approval:
                new_policy_total_premium += policy_data['BrokerFee']
                policy_data['BrokerFee'] = Decimal('0.0')  
                new_effective_date = policy.effective_date
                new_expiration_date = policy.expiration_date
                    
            if policy.intermediary and not policy.intermediary.uid == "0":
                policy_data['GeneralAgency'] = self.get_intermediary(policy)

            # In case the provider is Capital, we override the CancelTerms to 10 days.
            if self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
                policy_data['CancelTerms'] = 10
            else:
                policy_data['CancelTerms'] = policy.days_to_cancel

            logger.debug(f"Policy Data for {self.provider.short_name}", extra={"policy_data": policy_data})
            
            policies.append(PolicyDTO(**policy_data))
        
        # This is where we will create the extra policy for the broker fee if the provider agency has approval to finance their broker fees.
        if provider_agency and provider_agency.finance_broker_fee_approval and new_policy_total_premium > 0:
            if provider_agency.provider.short_name == 'agile':
                coverage_name = 'Financed Broker Fee'
                insurance_company = {
                    'SearchCode': 'FBF',
                }

            if provider_agency.provider.short_name == 'capital':
                coverage_name = 'FEE'
                insurance_company = {
                    'Name': 'FEE',
                    'SearchCode': 'FEE',
                    'Zip': '84020'
                }
            
            policy_data = {
                'CoverageType': coverage_name,
                'GrossPremium': new_policy_total_premium,
                'MinEarnedPercent': 0,
                'InceptionDate': new_effective_date,
                'ExpirationDate': new_expiration_date,
                'PolicyFee': 0,
                'TaxStampFee': 0,
                'BrokerFee': 0,
                'ShortRate': False,
                'PUCFilings': False,
                'Auditable': False,
                'InsuranceCompany': insurance_company,
            }
            policies.append(PolicyDTO(**policy_data))
            
        array_of_policies = ArrayOfPolicyDTO(Policy=policies)

        quote_data = {
            'Agency': agency,
            'Insured': insured,
            'Policies': array_of_policies, 
        }
        
        return QuoteDTO(**quote_data)

    async def generate_endorsement_body_data(self):
        """
        Generates the body data for the request to Finance Pro for an endorsement quote.

        Args:
            None.

        Returns:
            str: The body data for the endorsement quote request.

        Raises:
            Exception: If we did not find the necessary data in the fetched account details from Finance Pro.
        """
        
        # We first need to pull the account policy data from Finance Pro.
        # We will need the actual coverage type, insurance company ID, general agent ID and broker ID from that data to make an endorsement quote.
        account_policies = self.api.fetch_account_details()
        
        # Fetch Endorsement Data
        endorsement = (
            self.db.query(Endorsement)
            .filter(
                Endorsement.endorsement_uid == self.endorsement_uid,
                Endorsement.deleted_at.is_(None)
            )
            .first()
        )

        if not endorsement:
            raise GeneralException(f"Endorsement with UID {self.endorsement_uid} not found.")

        endorsement_policies = (
            self.db.query(EndorsementPolicy)
            .filter(
                EndorsementPolicy.endorsement_uid == endorsement.endorsement_uid,
                EndorsementPolicy.deleted_at.is_(None)
            )
            .all()
        )

        policies = []
        for endorsement_policy in endorsement_policies:
            provider_line_of_business = (
                self.db.query(ProviderLineOfBusiness)
                .filter(
                    ProviderLineOfBusiness.provider_uid == self.provider.provider_uid,
                    ProviderLineOfBusiness.line_of_business_uid == endorsement_policy.policy.line_of_business.line_of_business_uid,    
                )
                .first()
            )
            
            policy_fee = broker_fee = tax_stamp_fee = None
            fees_data = (
                self.db.query(EndorsementPolicyFee)
                .filter(EndorsementPolicyFee.endorsement_policy_id == endorsement_policy.id)
                .options(joinedload(EndorsementPolicyFee.fee))
                .all()
            )
            
            for fee_data in fees_data:
                if fee_data.fee.fee_type_id == Constants.FEETYPE_POLICY:
                    policy_fee = float(fee_data.fee.amount)
                elif fee_data.fee.fee_type_id == Constants.FEETYPE_BROKER:
                    broker_fee = float(fee_data.fee.amount)
                elif fee_data.fee.fee_type_id == Constants.FEETYPE_TAXSTAMP:
                    tax_stamp_fee = float(fee_data.fee.amount)
               
            brokerID = accountPolicyID = insurance_company_id = general_agent_id = None      
            for account_policy in account_policies.get("policies"):
                if account_policy.get("coverageType").lower() == provider_line_of_business.name.lower():
                    insurance_company_id = account_policy.get("insuranceCompanyID")
                    general_agent_id = account_policy.get("generalAgentID")
                    accountPolicyID = account_policy.get("id")
                    brokerID = account_policy.get("brokerID")
                    break
            
            if not (insurance_company_id and general_agent_id and accountPolicyID):
                raise GeneralException(f"Insurance Company ID or General Agent ID not found for Policy UID {endorsement_policy.policy_uid}")
            
            policies.append({
                "policyType": "Endorsement",
                "accountPolicyID": accountPolicyID,
                "grossPremium": float(endorsement_policy.premium),
                "inceptionDate": endorsement_policy.effective_date.strftime("%Y-%m-%d"),
                "expirationDate": endorsement_policy.policy.expiration_date.strftime("%Y-%m-%d"),
                "coverageType": endorsement_policy.policy.line_of_business.name,
                "insuranceCompanyID": insurance_company_id,
                "generalAgentID": general_agent_id,
                "brokerID": brokerID,
                "policyFee": policy_fee or 0.0,
                "brokerFee": broker_fee or 0.0,
                "taxStampFee": tax_stamp_fee or 0.0,
                "inspectionFee": 0.0,
                "minEarnedPercent": float(endorsement_policy.policy.minimum_earned_percent) if endorsement_policy.policy.minimum_earned_percent else 0.0,
                "unearnedFees": 0.0,
                "auditable": str(endorsement_policy.policy.auditable_policy).lower(),
                "shortRate": str(endorsement_policy.policy.has_short_rate_terms).lower(),
            })
    
        return {
            "policies": policies,
        }
    
    def generate_quote_id_data(self):   
        quote_id_data = {
            'quoteID': self.quote_id,
        }
        
        return QuoteIDDTO(**quote_id_data)
    
    async def get_account_details(self, account_number: str = None):
        """
        Gets the account details for the given account number from Finance Pro.

        Args:
            account_number (str): The account number to retrieve details for.
        
        Returns:
            dict: A dictionary containing the account details including quote ID, payment amount, next payment due date, ...
        
        Raises:
            None.
        """

        self.api = FinanceProAPI(self.provider.short_name, account_number)
        
        try:
            account_details = self.api.get_account_details()
            logger.info(f"Account Details Finance Pro Services", extra={"account_details": account_details})
        except Exception as e:
            slack_message = f"Get Account Details for provider: {self.provider.short_name} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return {
                'quote_id': None,
                'payment_amount': float(0.0),
                'next_payment_due_date': datetime.strptime('01/01/1970', "%m/%d/%Y").date(),
                'current_amount_due': float(0.0),
                'late_fee': float(0.0),
                'cancellation_fee': float(0.0),
            }

        next_payment_due_date = datetime.strptime(account_details["nextPaymentDueDate"], "%m/%d/%Y %I:%M:%S %p").date()

        return_data = {
            'quote_id': account_details["quoteID"],
            'payment_amount': account_details["curPaymentAmount"],
            'next_payment_due_date': next_payment_due_date,
            'current_amount_due': account_details["accountCalculations"]["totalCurrentAmountDue"],
            'late_fee': account_details["accountCalculations"]["lateChargesDue"],
            'cancellation_fee': account_details["accountCalculations"]["cancelFeesDue"],
        }

        return return_data
    
    async def get_quote_details(self, quote_number: str = None):
        """
        Gets the quote details for the given quote number from Finance Pro.

        Args:
            quote_number (str): The quote number to retrieve details for.
        
        Returns:
            dict: A dictionary containing the quote details including down payment, payment amount, ...
        
        Raises:
            None.
        """

        self.api = FinanceProAPI(self.provider.short_name)
        quote_details = self.api.get_quote_details(quote_number)

        return_data = {
            'down_payment': quote_details["downPayment"],
            'payment_amount': quote_details["paymentAmount"],
            'amount_financed': quote_details["amountFinanced"],
            'number_of_payments': quote_details["numberOfPayments"],
        }

        return return_data
    
    # Methods to create the XML data structure
    # ========================================
    
    def create_auth_header_xml(self, auth_header, envelope_nsmap, ns0_nsmap):
        header = self.create_xml_element('soap-env:Header', nsmap=envelope_nsmap)
        auth_header_element = self.create_xml_element('ns0:AuthHeader', nsmap=ns0_nsmap)
        auth_header_element.append(self.create_xml_element('ns0:Key', auth_header.Key, nsmap=ns0_nsmap))

        login = self.create_xml_element('ns0:Login', nsmap=ns0_nsmap)
        login.append(self.create_xml_element('ns0:LoginName', auth_header.Login.LoginName, nsmap=ns0_nsmap))
        if hasattr(auth_header.Login, 'LoginPassword'):
            login.append(self.create_xml_element('ns0:LoginPassword', auth_header.Login.LoginPassword, nsmap=ns0_nsmap))
        auth_header_element.append(login)

        auth_header_element.append(self.create_xml_element('ns0:LogImport', 'true', nsmap=ns0_nsmap))
        header.append(auth_header_element)

        return header
    
    def create_xml(self, auth_header, data, method="SubmitQuote"):
        envelope_nsmap = {'soap-env': 'http://www.w3.org/2003/05/soap-envelope'}
        ns0_nsmap = {'ns0': 'http://www.financepro.com/financepro/WebServices/'}

        envelope = self.create_xml_element('soap-env:Envelope', nsmap=envelope_nsmap)

        header = self.create_auth_header_xml(auth_header, envelope_nsmap, ns0_nsmap)
        envelope.append(header)

        body = self.create_xml_element('soap-env:Body', nsmap=envelope_nsmap)

        xml_string = None
        data_element = None

        if method == "SubmitQuote":
            data_element = self.create_xml_element('ns0:SubmitQuote', nsmap=ns0_nsmap)
            q = self.create_xml_element('ns0:q', nsmap=ns0_nsmap)
            self.model_to_xml(q, data, namespace_prefix='ns0')
            data_element.append(q)
        elif method == "GetQuoteByID":
            data_element = self.create_xml_element('ns0:GetQuoteByID', nsmap=ns0_nsmap)
            self.model_to_xml(data_element, data, namespace_prefix='ns0')
        elif method == "GetQuoteAgreementURL":
            data_element = self.create_xml_element('ns0:GetQuoteAgreementURL', nsmap=ns0_nsmap)
            self.model_to_xml(data_element, data, namespace_prefix='ns0')

        body.append(data_element)
        envelope.append(body)

        xml_string = etree.tostring(envelope, pretty_print=True).decode('utf-8')

        return xml_string
    
    def create_xml_element(self, tag: str, text: Optional[str] = None, attrib: dict = None, nsmap: dict = None) -> etree.Element:
        if ":" in tag:
            prefix, local = tag.split(":")
            namespace = nsmap.get(prefix) if nsmap else None
            if not namespace:
                raise ValueError(f"Prefix {prefix} not found in nsmap")
            element = etree.Element(QName(namespace, local), nsmap=nsmap)
        else:
            element = etree.Element(tag, nsmap=nsmap)
            
        if text:
            element.text = text
        if attrib:
            updated_attrib = {QName(nsmap.get(k.split(":")[0]) if ":" in k else None, k): v for k, v in attrib.items()}
            element.attrib.update(updated_attrib)
        return element

    def model_to_xml(self, element: etree.Element, model: BaseModel, namespace_prefix: str = None) -> None:
        nsmap = element.nsmap if namespace_prefix else None
        for field_name, field_value in model:
            tag = f"{namespace_prefix}:{field_name}" if namespace_prefix else field_name
            if field_value is None:
                continue
            if isinstance(field_value, BaseModel):
                child_element = self.create_xml_element(tag, nsmap=nsmap)
                self.model_to_xml(child_element, field_value, namespace_prefix)
                element.append(child_element)
            elif isinstance(field_value, list):
                for item in field_value:
                    child_element = self.create_xml_element(tag, nsmap=nsmap)
                    self.model_to_xml(child_element, item, namespace_prefix)
                    element.append(child_element)
            else:
                if isinstance(field_value, bool):
                    field_value = str(field_value).lower()  # Convert boolean to lowercase string
                child_element = self.create_xml_element(tag, str(field_value), nsmap=nsmap)
                element.append(child_element)

    def get_headers(self):
        return {
            "Content-Type": "text/xml; charset=utf-8",
        }
