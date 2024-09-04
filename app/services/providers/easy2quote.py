import json
import os
import aiohttp
import requests
import time

from sqlalchemy.orm import Session

from app.schemas.finance_application import QuoteDTO as FAQuoteDTO
from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.provider.easy2quote import (
    AuthHeaderDTO, 
    LoginDTO,
    QuoteDTO,
    PolicyDTO,
    QuoteIDDTO
)

from app.models.provider.provider import Provider
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness
from app.models.provider.provider_carrier import ProviderCarrier

from app.services.providers.provider_contract import ProviderContract

from app.utils.constants import Constants
from app.utils.exceptions import InternalException
from app.utils.slack import Slack
from app.utils.json import custom_serializer

class Easy2QuoteService(ProviderContract):

    namespaces = {
        'soap': 'http://www.w3.org/2003/05/soap-envelope',
        'xsi': 'http://www.w3.org/2001/XMLSchema-instance',
        'xsd': 'http://www.w3.org/2001/XMLSchema',
        'ns': 'http://www.financepro.com/financepro/WebServices/'
    }

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        print(f"Start time: {time.time()}")
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = os.environ.get("PROVIDERS_EASY2QUOTE_URL")
        self.quote_id = None
        print("Easy2Quote Service Initialized")

    async def create_quote(self, finance_application: FinanceApplicationDTO) -> FAQuoteDTO:
        print(f"Create quote for {self.provider.short_name} - In Easy2Quote Service")
        self.finance_application = finance_application
        quote_request_body_data = await self.generate_body_data()

        print(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
        
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_request_body_data, headers=headers) as response:
                    print(f"Response status provider {self.provider.short_name}: {response.status}")
                    if response.status == 200:
                        response_text = await response.text()
                        quote_data = await self.process_quote_response(response_text, session)   
                        print(f"Quote Data for {self.provider.short_name}: {quote_data}")        
                        return FAQuoteDTO(**quote_data)
                    else:
                        response_text = await response.text()
                        slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Create Quote for provider: {self.provider.short_name} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
    async def refresh_quote(self, quote_id: str = None) -> FAQuoteDTO:
        if not quote_id:
            raise InternalException("No Quote UID found")
        
        self.quote_id = int(quote_id)
        
        # Pull the latest Quote data from FinancePro
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
        }
        quote_body_data = await self.generate_body_data(method='GetQuoteByID')
        response = requests.post(self.url, data=quote_body_data, headers=headers)

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        quote_data = await self.process_quote_response(response_text, session) 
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

    
    async def process_quote_response(self, response, session):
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

        # get the Finance Agreement URL
        headers = {
            "Content-Type": "text/xml; charset=utf-8",
        }
        agreement_url_body_data = await self.generate_body_data(method='GetQuoteAgreementURL')
        #agreement_response = requests.post(self.url, data=agreement_url_body_data, headers=headers)
        async with session.post(self.url, data=agreement_url_body_data, headers=headers) as agreement_response:
            if agreement_response.status == 200:
                agreement_response_text = await agreement_response.text()
                xml_response_bytes = agreement_response_text.encode('utf-8')
                agreement_root = etree.fromstring(xml_response_bytes)

                quote_data['quote_url'] = agreement_root.xpath('//ns:GetQuoteAgreementURLResult/text()', namespaces=self.namespaces)[0]

        return quote_data
    
    async def generate_body_data(self, method: str = 'SubmitQuote'):
        print(f"Generate Body Data for {self.provider.short_name}")
        auth_header = await self.get_auth_header()

        print(f"Generate Quote Data for {self.provider.short_name}")
        if method == 'SubmitQuote':
            quote = await self.generate_quote_data()

            body_data = {
                "Header": {
                    "AuthHeader": auth_header.dict()
                },
                "Body": {
                    "SubmitQuote": {
                        "q": quote.dict(),
                        "ReplaceExisting": False
                    }
                }
            }
            print(f"Body Data before JSON: {body_data}")
            body_data = json.dumps(body_data, default=custom_serializer)
            print(f"Quote Data for {self.provider.short_name}: {body_data}")

        return body_data

    async def get_auth_header(self):
        
        login = {
            'LoginName': self.get_credential('login_name'),
        }
        if self.get_credential('login_password') != 'SKIP':
            login['LoginPassword'] = self.get_credential('login_password')

        auth_header_data = {
            'Key': self.get_credential('key'),
            'Login': login,
            'SiteID': self.get_credential('site_id'),
            'LogImport': True,
        }
        
        return AuthHeaderDTO (**auth_header_data)

    def get_credential(self, credential_name: str):
        print(f"Get Credential for {self.provider.short_name}: {credential_name}")
        
        credential = os.environ.get(
            f"PROVIDERS_{self.provider.short_name}_{credential_name}".upper()
        )

        print(f"Credential for {self.provider.short_name}: {credential_name} - {credential}")
        
        return credential

    async def generate_quote_data(self):
        print(f"Generate Quote Data for {self.provider.short_name}")
        provider_reference = json.loads(self.provider.references)
        agency = {
            'Name': self.finance_application.agency.name,
            'SearchCode': self.finance_application.agency.uid,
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
        print(f"Agency for {self.provider.short_name}: {agency}")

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

        print(f"Insured for {self.provider.short_name}: {insured}")

        policies = []
        for policy in self.finance_application.policies:
            coverage = self.db.query(ProviderLineOfBusiness).filter(
                ProviderLineOfBusiness.line_of_business_uid == policy.line_of_business.uid,
                ProviderLineOfBusiness.provider_uid == self.provider.provider_uid
            ).first()

            if not coverage:
                slack_message = f"No Line of Business found for provider {self.provider.short_name} ({self.provider.provider_uid}) and Line of business UID {policy.line_of_business.uid}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                coverage_name = policy.line_of_business.name
            else:
                coverage_name = coverage.name

            carrier = self.db.query(ProviderCarrier).filter(
                ProviderCarrier.carrier_uid == policy.carrier.uid,
                ProviderCarrier.provider_uid == self.provider.provider_uid
            ).first()

            if not carrier:
                slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) and Carrier UID {policy.carrier.uid}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                insurance_company = {
                    'Name': policy.carrier.name,
                }
            else:
                insurance_company = {
                    'SearchCode': carrier.reference,
                }
            
            policy_data = {
                'ReferenceNumber': policy.uid,
                'InceptionDate': policy.effective_date,
                'ExpirationDate': policy.expiration_date,
                'PolicyNumber': policy.policy_number,
                'CoverageType': coverage_name,
                'GrossPremium': policy.premium,
                'MinEarnedPremium': policy.minimum_earned_percent,
                'PolicyFee': policy.fees.policy_fee.amount,
                'PolicyTerm': policy.policy_term,
                'TaxStampFee': policy.fees.tax_stamp_fee.amount,
                'BrokerFee': policy.fees.broker_fee.amount,
                'ShortRate': False if policy.has_short_rate_terms is None else policy.has_short_rate_terms,
                'PUCFilings': False if policy.has_filings is None else policy.has_filings,
                'Auditable': False if policy.auditable_policy is None else policy.auditable_policy,
                'InsuranceCompany': insurance_company,
            }

            if self.provider.provider_uid == Constants.PROVIDER_CAPITAL:
                policy_data['CancelTerms'] = 10
            else:
                policy_data['CancelTerms'] = policy.days_to_cancel

            policies.append(PolicyDTO(**policy_data))

        quote_data = {
            'Agency': agency,
            'Insured': insured,
            'Policies': policies, 
        }
        
        return QuoteDTO(**quote_data)

    def generate_quote_id_data(self):   
        quote_id_data = {
            'quoteID': self.quote_id,
        }
        
        return QuoteIDDTO(**quote_id_data)