import json
import os
import aiohttp
import requests
import time

from sqlalchemy.orm import Session, joinedload

from app.models.carrier import Carrier
from app.models.address import Address
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.schemas.finance_application import QuoteDTO as FAQuoteDTO
from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.provider.easy2quote import (
    AuthHeaderDTO, 
    QuoteDTO,
    PolicyDTO,
    QuoteIDDTO
)

from app.models.provider.provider import Provider
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness
from app.models.provider.provider_carrier import ProviderCarrier

from app.services.providers.provider_contract import ProviderContract
from app.services.providers.financepro import FinanceProService

from app.utils.constants import Constants
from app.utils.exceptions import InternalException
from app.utils.slack import Slack
from app.utils.json import custom_serializer
from app.utils.api_log_decorator import log_api_call

class Easy2QuoteService(ProviderContract):

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        print(f"Start time: {time.time()}")
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = os.environ.get("PROVIDERS_EASY2QUOTE_URL")
        self.quote_id = None
        print("Easy2Quote Service Initialized")

    @log_api_call(api_name="Easy2Quote")
    async def create_quote(self, finance_application: FinanceApplicationDTO) -> FAQuoteDTO:
        print(f"Create quote for {self.provider.short_name} - In Easy2Quote Service")
        
        for policy in finance_application.policies:
            if policy.intermediary and policy.intermediary.uid == "int_2mUU5e4KUy58fyUKjvqzfnCG0Fx":
                return None
        
        self.finance_application = finance_application
        quote_request_body_data = await self.generate_body_data()

        print(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
        
        headers = {
            "Content-Type": "application/json",
            "X-API-KEY": os.environ.get("PROVIDERS_CAPITAL_X_API_KEY")
        }

        print(f"URL for {self.provider.short_name}: {self.url}")
        print(f"Headers for {self.provider.short_name}: {headers}")

        url = self.url+"/quotes/submit"
        print(f"URL for {self.provider.short_name}: {url}")

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url=url, data=quote_request_body_data, headers=headers) as response:
                    print(f"Response status provider {self.provider.short_name}: {response.status}")
                    if response.status == 200:
                        response_text = await response.text()
                        # check if response_text has Body as key
                        if "Body" in response_text:
                            response_data = json.loads(response_text)
                            quote_data = await self.process_quote_response(response_data["Body"]["SubmitQuoteResponse"]["SubmitQuoteResult"], session)   
                            return FAQuoteDTO(**quote_data)
                        else:
                            slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                            return None
                    else:
                        response_text = await response.text()
                        slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
                    
        except Exception as e:
            slack_message = f"Create Quote for provider: {self.provider.short_name} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
    
    @log_api_call(api_name="Easy2Quote")
    async def refresh_quote(self, quote_id: str = None) -> FAQuoteDTO:
        finance_pro_service = FinanceProService(self.db, self.provider)

        return await finance_pro_service.refresh_quote(quote_id)

    
    async def process_quote_response(self, response, session):
        print(f"Start Extract Data")
        # Extract data
        self.quote_id = response["QuoteID"]
                    
        quote = response["Quote"]
        quote_terms = {
            'due_at_signing': quote["DownPayment"],
            'amount_financed': quote["AmountFinanced"],
            'number_of_payments': quote["NumberOfPayments"],
            'payment_amount': quote["PaymentAmount"],
            'first_payment_due': quote["FirstPaymentDue"],
            'effective_apr': quote["EffectiveAPR"],
            'interest_rate': quote["InterestRate"],
            'finance_charge': quote["FinanceCharge"],
        }

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': quote["QuoteNumber"],
            'quote_id': str(self.quote_id),
            'quote_terms': quote_terms,
            'external_identifiers': {
                'importId': response["ImportID"],
                'QuoteNumber': quote["QuoteNumber"],
            }
        }

        print(f"Start pulling Finance Agreement")

        # get the Finance Agreement URL
        finance_pro_service = FinanceProService(self.db, self.provider)
        quote_data['quote_url'] = await finance_pro_service.get_quote_agreement_url(self.quote_id)

        print(f"Quote Data: {quote_data}")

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

            carrier = (
                self.db.query(Carrier).filter(
                    Carrier.carrier_uid == policy.carrier.uid
                ).join(
                    Address, Carrier.address_uid == Address.address_uid
                ).options(
                    joinedload(Carrier.address)
                ).first()
            )
            
            provider_carrier = self.db.query(ProviderCarrier).filter(
                ProviderCarrier.carrier_uid == policy.carrier.uid,
                ProviderCarrier.provider_uid == self.provider.provider_uid
            ).first()

            if not provider_carrier:
                slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) and Carrier UID {policy.carrier.uid}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                insurance_company = {
                    'Name': policy.carrier.name,
                }

                if not carrier:
                    slack_message = f"No Address found for Carrier UID {policy.carrier.uid}"
                    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                else:
                    insurance_company['Address1'] = carrier.address.address1
                    insurance_company['City'] = carrier.address.city
                    insurance_company['State'] = carrier.address.state
                    insurance_company['Zip'] = carrier.address.zip

            else:
                insurance_company = {
                    'SearchCode': provider_carrier.reference,
                    'Name': policy.carrier.name
                }
                if carrier:
                    insurance_company['Address1'] = carrier.address.address1
                    insurance_company['City'] = carrier.address.city
                    insurance_company['State'] = carrier.address.state
                    insurance_company['Zip'] = carrier.address.zip
            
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

            if policy.intermediary:
                # check if we find the intermediary in table provider_intermediary
                provider_intermediary = self.db.query(ProviderIntermediary).filter(
                    ProviderIntermediary.intermediary_uid == policy.intermediary.uid,
                    ProviderIntermediary.provider_uid == self.provider.provider_uid
                ).first()

                if provider_intermediary:
                    intermediary = {
                        'SearchCode': provider_intermediary.reference
                    }
                else:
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

                policy_data['GeneralAgency'] = intermediary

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