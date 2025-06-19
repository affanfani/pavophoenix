from datetime import datetime
import os
import asyncio
import aiohttp
import requests
import decimal
import time
import html
import re
import base64
import json
import xml.etree.ElementTree as ET
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Optional
from lxml import etree
from lxml.etree import QName

from app.models.application.application import Application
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

from app.services.finance_application import FinanceApplicationService
from app.services.providers.provider_contract import ProviderContract

from app.utils.constants import Constants
from app.utils.exceptions import InternalException
from app.utils.slack import Slack

class FirstLinkService(ProviderContract):

    slack_util = Slack()
    
    def __init__(self, db: Session, provider: Provider = None):
        print(f"Start time: {time.time()}")
        super().__init__(db, provider)
        self.client_service = None
        self.finance_application = None
        self.url = os.environ.get("PROVIDERS_FIRSTLINK_URL")
        self.quote_id = None
        self.intermediary_uid = None
        self.endorsement_uid = None
        self.effective_date=None
        print("First Link Service Initialized")

    async def create_quote(self, finance_application: FinanceApplicationDTO, endorsement_uid=None) -> FAQuoteDTO:
        print("haha")
        print(f"Create quote for {self.provider.short_name} - In FP Service")
        self.endorsement_uid = endorsement_uid
        self.finance_application = finance_application

        if self.endorsement_uid:
            print(endorsement_uid, "the uid")
            return await self.import_ap_quote()
        
        quote_request_body_data = await self.generate_body_data()
        print (quote_request_body_data,"quote_request_body_data")
    
        print(f"Quote Request Body Data for {self.provider.short_name}: {quote_request_body_data}")
    
        headers = {
            "Content-Type": "text/plain",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=quote_request_body_data, headers=headers) as response:
                if response.status == 200:
                    response_text = await response.text()
                    print(f"SUCCESS First: Response Text: {response_text}")
                    quote_data = await self.process_quote_response(response_text, session)        
                    
                    if quote_data is None:     
                            return None
                    
                    return FAQuoteDTO(**quote_data)
                else:
                    response_text = await response.text()
                    print("--------------------------------------------------")
                    print(f"FAIL First: Response Text: {response_text}")
                    slack_message = f"Create Quote for provider: {self.provider.short_name} failed with status code {response.status}: {response_text}"
                    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                    return None
        
    async def refresh_quote(self, quote_id: str = None) -> FAQuoteDTO:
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

        print(f"Refresh Quote for {self.provider.short_name} - In FP Service")
        print(f"Refresh Quote ID: {quote_id}")
        
        quote_body_data = await self.generate_body_data(method='GetQuoteByID')

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(self.url, data=quote_body_data, headers=headers) as response:
                    if response.status == 200:
                        response_text = await response.text()
                        print(f"SUCCESS First: Response Text: {response_text}")
                        quote_data = await self.process_quote_response(response_text, session)

                        if quote_data is None:     
                            return None
                        
                        return FAQuoteDTO(**quote_data)
                    else:
                        response_text = await response.text()
                        print("--------------------------------------------------")
                        print(f"FAIL First: Response Text: {response_text}")
                        slack_message = f"Refresh Quote for quoteID: {quote_id} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
        except Exception as e:
            slack_message = f"Refresh Quote for quoteID: {quote_id} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

    async def get_payment_url(self, finance_application: FinanceApplicationDTO, quote_id: str = None) -> str:
        print(f"Get Payment URL Finance Pro for {self.provider.short_name}")
        self.finance_application = finance_application
        application = self.db.query(Application).filter(Application.id == self.finance_application.application_id).first()
        return f"https://portal.pavoinsure.com/insured/dashboard/{application.application_uid}"
    
    async def process_quote(self, quote_id: str = None, dp_amount: decimal.Decimal = 0):

        print(f"ProviderService - Processing quote for FirstLink: {quote_id} ({dp_amount})")
        if not quote_id:
            raise InternalException("No Quote UID found")
        
        self.quote_id = int(quote_id)
        # Pull the latest Quote data from FIRST Link
        headers = {
            "Content-Type": "text/plain",
        }
        
        process_quote_body_data = await self.process_quote_request_body(dp_amount)
        
        print(f"ProviderService - Process Quote Body Data: {process_quote_body_data}")

        try:
            async with aiohttp.ClientSession() as session:
                print(f"ProviderService - Process Quote URL: {self.url}")
                print(f"ProviderService - Process Quote Headers: {headers}")
                async with session.post(self.url, json=process_quote_body_data, headers=headers) as response:
                    print(f"ProviderService - Process Quote Response: {response.status}")
                    if response.status == 200:
                        response_text = await response.text()
                        return json.loads(response_text)
                    else:
                        response_text = await response.text()
                        slack_message = f"Process Quote for quoteID: {quote_id} failed with status code {response.status}: {response_text}"
                        self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                        return None
        except Exception as e:
            slack_message = f"Process Quote for quoteID: {quote_id} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

    async def process_quote_response(self, response, session):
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
            #raise ValueError("Could not find the ImportQuoteResult content in the response.")
        
        # Decode the inner XML entities
        inner_xml = html.unescape(import_quote_result)

        wrapped_inner_xml = f'<Root>{inner_xml}</Root>'
        wrapped_inner_xml = wrapped_inner_xml.strip()
        wrapped_inner_xml = wrapped_inner_xml.encode('utf-8').decode('utf-8-sig')

        # convert special character & to &amp;
        wrapped_inner_xml = wrapped_inner_xml.replace("&", "&amp;")

        print(f"Wrapped Inner XML Length: {len(wrapped_inner_xml)}")
        print(f"Wrapped Inner XML Content: {wrapped_inner_xml}")
        print(f"Number of <Root> tags: {wrapped_inner_xml.count('<Root>')}")

        # Parse the inner XML
        try:
            parser = etree.XMLParser(remove_blank_text=True, recover=False)
            inner_root = etree.fromstring(wrapped_inner_xml.encode('utf-8'))

        except etree.XMLSyntaxError as e:
            print(f"XML Syntax Error: {e}")
            # Optionally, log the problematic XML for further analysis
            print(f"Problematic XML: {wrapped_inner_xml}")
            return None
        except Exception as e:
            print(f"Unexpected Error: {e}")
            return None
        
        # Extract desired fields
        quote_information = inner_root.find('.//QuoteInformation')
        if quote_information is None:
            print("QuoteInformation element not found.")
            return None
        print(f"First Link - Response Inner Root: {inner_root}")
        other_info_element = quote_information.find('OtherInfo')
        if other_info_element is not None:
            # Serialize child elements to string
            quote_other_info = ''.join([etree.tostring(child, encoding='unicode') for child in other_info_element])
            print(f"First Link - Quote Other Info: {quote_other_info}")
        else:
            print("OtherInfo element not found.")
            quote_other_info = None
        print(f"First Link - Quote Other Info: {quote_other_info}")
        print(f"First Link - QuoteNumber: {quote_information.find('QuoteNumber').text}")

        quote_details = {
            'QuoteNumber': quote_information.find('QuoteNumber').text,
            'TotalPaymentAmount': quote_information.find('TotalPaymentAmount').text,
            'TotalPremium': quote_information.find('TotalPremium').text,
            'DownPayment': quote_information.find('DownPayment').text,
            'AmountFinanced': quote_information.find('AmountFinanced').text,
            'FinanceCharge': quote_information.find('FinanceCharge').text,
            'DocStampTax': quote_information.find('DocStampTax').text,
            'NonRefundableFee': quote_information.find('NonRefundableFee').text,
            'NumberOfInstallments': quote_information.find('NumberOfInstallments').text,
            'InstallmentAmount': quote_information.find('InstallmentAmount').text,
            'APR': quote_information.find('APR').text,
            'AgentReferralFeeAmount': quote_information.find('AgentReferralFeeAmount').text,
            'QuotingForReferralFeeAmount': quote_information.find('QuotingForReferralFeeAmount').text,
        }
        print(f"First Link - Quote Details: {quote_details}")

        # Encode special characters in the XML string quote_other_info
        #quote_other_info = html.escape(quote_other_info)
        #print(f"First Link - Quote Other Info (Encoded): {quote_other_info}")
        
        first_installment_due_str = self.extract_xml_field_lxml(quote_other_info, "FirstInstallmentDueDate")
        if first_installment_due_str:
            try:
                parsed_date = datetime.strptime(first_installment_due_str, "%m/%d/%Y")
                first_installment_due_formatted = parsed_date.strftime("%Y-%m-%d")
                print(f"FirstInstallmentDueDate (Formatted): {first_installment_due_formatted}")
            except ValueError as ve:
                print(f"Date Parsing Error: {ve}")
                first_installment_due_formatted = None
        else:
            print("FirstInstallmentDueDate element is empty or missing.")
            first_installment_due_formatted = None

        print(f"First Link - First Payment Due: {first_installment_due_formatted}")
        
        quote_terms = {
            'due_at_signing': quote_information.find('DownPayment').text,
            'amount_financed': quote_information.find('AmountFinanced').text,
            'number_of_payments': quote_information.find('NumberOfInstallments').text,
            'payment_amount': quote_information.find('InstallmentAmount').text,
            'first_payment_due': first_installment_due_formatted,
            'effective_apr': quote_information.find('APR').text,
            'finance_charge': quote_information.find('FinanceCharge').text,
        }

        print(f"First Link - Quote Terms: {quote_terms}")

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

        print(f"First Link - Quote Data: {quote_data}")

        # Extract the PFA field
        pfa_element = inner_root.find('.//PFA')
        pfa_base64 = pfa_element.text if pfa_element is not None else None

        # Decode the Base64 PFA content to binary
        if pfa_base64:
            pfa_binary = base64.b64decode(pfa_base64)
        else:
            slack_message = f"FirstLink - PFA content is missing."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            raise ValueError("PFA content is missing.")
        
        print(f"First Link - PFA Binary Length: {len(pfa_binary)}")
        quote_data['pfa_binary'] = pfa_binary

        return quote_data
    
    async def generate_body_data(self, method: str = 'SubmitQuote'):
        auth_header = await self.get_auth_header()

        print(f"Generate Quote Data for {self.provider.short_name}")

        if method == 'SubmitQuote':
            quote = await self.generate_quote_data()
            xml_body_data = self.create_request_xml(quote)
        elif method == 'GetQuoteByID':
            quote = await self.generate_quote_id_data()
            xml_body_data = self.create_request_xml(quote, method='GetQuoteByID')

        return xml_body_data

    async def get_auth_header(self):
        intermediary_cred = self.get_credential()

        if intermediary_cred is None:
            return None
        
        print(f"Intermediary Credentials: {intermediary_cred}")
        
        auth_header_data = {
            'UserName': intermediary_cred.username,
            'Password': intermediary_cred.password,
            'PortfolioCode': 900,
            'UserType': 'Entity'
        }

        return AuthenticationDTO(**auth_header_data)

    def get_credential(self):
        print('Get Credential for First Link')
        print(f"Provider: {self.provider.short_name}")
        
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
        
        
        print(f"Get Credential for {self.provider.short_name}: {credential_name}")
        
        credential = os.environ.get(
            f"PROVIDERS_{self.provider.short_name}_{credential_name}".upper()
        )

        print(f"Credential for {self.provider.short_name}: {credential_name} - {credential}")
        
        return credential

    async def generate_quote_data(self):
        print(f"Generate Quote Data for {self.provider.short_name}")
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
        if len(self.finance_application.insured.name) > 40:
            customer_info['Name_1'] = self.finance_application.insured.name[:40]
            customer_info['Name_2'] = self.finance_application.insured.name[40:80]
        else:
            customer_info['Name_1'] = self.finance_application.insured.name

        if len(self.finance_application.insured.business_address.address1) > 40:
            customer_info['Address_Line_1'] = self.finance_application.insured.business_address.address1[:40]
            customer_info['Address_Line_2'] = self.finance_application.insured.business_address.address1[40:80]
        else:
            customer_info['Address_Line_1'] = self.finance_application.insured.business_address.address1


        broker_fee = 0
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
                slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) and Carrier  {policy.carrier.name} ({policy.carrier.uid})"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                
                insurance_company = {
                    'Name': policy.carrier.name,
                    'id': policy.carrier.uid,
                }
                
                if policy.carrier.address:
                    insurance_company['Address'] = policy.carrier.address.address1
                    insurance_company['City'] = policy.carrier.address.city
                    insurance_company['Region'] = policy.carrier.address.state
                    insurance_company['Postal_Code'] = policy.carrier.address.zip
                    insurance_company['Country'] = "US"
                
            else:
                insurance_company = {
                    'Code': carrier.reference,
                    'id': policy.carrier.uid,
                }

            earned_taxes_fees = policy.fees.policy_fee.amount
            financed_taxes_fees = policy.fees.tax_stamp_fee.amount

            return_method = 'Short-Rate' if policy.has_short_rate_terms else 'Pro-Rata'
                
            date_obj = datetime.strptime(policy.effective_date, "%Y-%m-%d")
            effective_date = date_obj.strftime("%m/%d/%Y")

            policy_data = {
                'Effective_Date': effective_date,
                'Coverage_Code': coverage_name,
                'Policy_Term': str(policy.policy_term),
                'Days_To_Cancel': str(policy.days_to_cancel),
                'Premium': str(policy.premium),
                'Earned_Taxes_Fees': str(earned_taxes_fees),
                'Financed_Taxes_Fees': str(financed_taxes_fees),
                'Return_Method': return_method,
                'Minimum_Earned_Premium_Percent': str(policy.minimum_earned_percent),
            }

            print(f"Insurance Company: {insurance_company}")
            if "Code" in insurance_company:
                policy_data['Carrier_Code'] = insurance_company['Code']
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
                # check if we find the intermediary in table provider_intermediary
                provider_intermediary = self.db.query(ProviderIntermediary).filter(
                    ProviderIntermediary.intermediary_uid == policy.intermediary.uid,
                    ProviderIntermediary.provider_uid == self.provider.provider_uid
                ).first()

                if provider_intermediary:
                    policy_data['GA_Code'] = provider_intermediary.reference
                else:
                    intermediary_data = policy.intermediary
                    
                    policy_data['GA_Name'] = intermediary_data.name
                    
                    if intermediary_data.address:
                        policy_data['GA_Address'] = intermediary_data.address.address1
                        policy_data['GA_City'] = intermediary_data.address.city
                        policy_data['GA_Regioin'] = intermediary_data.address.state
                        policy_data['GA_Postal_Code'] = intermediary_data.address.zip
                        policy_data['GA_Country'] = "US"

            print(f"Policy Data: {policy_data}")
            
            policies.append(PolicyDTO(**policy_data))
            broker_fee += policy.fees.broker_fee.amount
        
        policy_count = policies.__len__()
        policy_info = {
            "Policy_Count": str(policy_count),
            "Policy": policies
        }

        # Check if we have an reference for the agency
        provider_agency = self.db.query(ProviderAgency).filter(
            ProviderAgency.agency_uid == self.finance_application.agency.uid,
            ProviderAgency.provider_uid == self.provider.provider_uid
        ).first()
        
        if provider_agency and provider_agency.finance_broker_fee_approval:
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

        print(f"First Link - Create Quote Data: {firstlink_data}")

        return FirstLinkRequestDTO(**firstlink_data)
    
    async def generate_quote_id_data(self): 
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
            print(f"First Link - Quote Info to XML: {request.Data.QuoteInfo}")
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
            print(quote_number, "the quote number")
            self.quote_id = quote_number
        else:
            if account_number:
                print(account_number, "the account number (fallback)")
            else:
                raise Exception("Neither QuoteNumber nor AccountNumber found in external_identifiers")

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

        # Prepare the quote_data dictionary
        quote_data = {}

        for ep in endorsement_policies:
            policy = (
                self.db.query(Policy)
                .filter(
                    Policy.policy_uid == ep.policy_uid,
                    Policy.deleted_at.is_(None)
                )
                .first()
            )
            if not policy:
                print(f"Policy not found for UID {ep.policy_uid}")
                continue  # to check against the other policy in endorsement_policies (helpfull in future as well)

            policy_number = policy.policy_number if policy.policy_number else "TBD"
            policy_term = policy.policy_term if policy.policy_term else 12
            days_to_cancel = policy.days_to_cancel if policy.days_to_cancel else 0

            coverage_code = "GL"  # Default fallback
            if policy.line_of_business_uid:
                lob = (
                    self.db.query(LineOfBusiness)
                    .filter(LineOfBusiness.line_of_business_uid == policy.line_of_business_uid)
                    .first()
                )
                coverage_code = lob.name if lob else "GL"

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
                    print(f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid}) ")
                    slack_message = f"No Carrier found for provider {self.provider.short_name} ({self.provider.provider_uid})"
                    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                    # we may not have the carrier and the carrier_code in every case so use the adress,city,region,etc of carrier
                    carrier_obj = policy.carrier
                    if carrier_obj:
                        carrier_info["Carrier_Name"] = carrier_obj.name
                        if carrier_obj.address:
                            carrier_info["Carrier_Address"] = carrier_obj.address.address1
                            carrier_info["Carrier_City"] = carrier_obj.address.city
                            carrier_info["Carrier_Region"] = carrier_obj.address.state
                            carrier_info["Carrier_Postal_Code"] = carrier_obj.address.zip
                            carrier_info["Carrier_Country"] = "US"

            # Get the premium from EndorsementPolicy
            premium = (
                self.db.query(EndorsementPolicy)
                .filter(EndorsementPolicy.endorsement_uid == endorsement.endorsement_uid)
                .first()
            )
            premium_amount = premium.premium if premium else 0
            id = premium.id if premium else None

            # Get Financed_Taxes_Fees from EndorsementPolicyFee
            financed_taxes_fees = 0
            earned_taxes_fees = 0
            earned_broker_fee=0
            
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
            self.effective_date=effective_date_str

            # Add policy information to the quote_data dictionary
            quote_data = {
                "Policy_Number": policy_number,
                "Policy_Term": str(policy_term),
                "Days_To_Cancel": str(days_to_cancel),
                "Coverage_Code": coverage_code,
                "Premium": str(premium_amount),
                "Effective_Date": effective_date_str,
                "Earned_Taxes_Fees": str(earned_taxes_fees),
                "Financed_Taxes_Fees": str(financed_taxes_fees),
                "Earned_Broker_Fee": str(earned_broker_fee),
                **carrier_info  # This will add Carrier_Code or Carrier_Name, etc.
            }

            if quote_number:
                quote_data["Quote_Number"] = str(quote_number)
            elif account_number:
                quote_data["Account_Number"] = str(account_number)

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
        auth_header = await self.get_auth_header()

        # Convert data to XML
        xml_payload = self.generate_import_ap_quote_json(endorsement_data=endorsement_data, auth=auth_header)
        print("ImportAPQuote XML Payload:\n", xml_payload)

        headers = {
            "Content-Type": "text/plain",
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.url, data=xml_payload, headers=headers) as response:
                response_text = await response.text(errors='ignore')
                if response.status == 200:
                    print(response_text, "the response text")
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
                "Authentication": {
                    "UserName": auth.UserName,
                    "Password": auth.Password,
                    "PortfolioCode": str(auth.PortfolioCode),
                    "UserType": auth.UserType
                },
                "Action": "ImportAPQuote",
                "Data": {
                    "ReturnQuoteInfo": "True",
                    "ReturnPFA": "True",
                    "APQuoteInfo": {
                        "CustomerInfo": {},
                        "PolicyInfo": {
                            "Policy_Count": "1",
                            "Policy": {}
                        },
                        "TermsInfo": {
                            "@Create_Quote": "True"
                        }
                    }
                }
            }
        }
        
        # Add the AccountNumber or QuoteNumber dynamically
        if "Quote_Number" in endorsement_data:
            request_data["Request"]["Data"]["APQuoteInfo"]["CustomerInfo"]["@Quote_Number"] = endorsement_data["Quote_Number"]

        if "Account_Number" in endorsement_data:
            request_data["Request"]["Data"]["APQuoteInfo"]["CustomerInfo"]["@Account_Number"] = endorsement_data["Account_Number"]

        # Map endorsement data to policy fields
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
            "Earned_Broker_Fee": "@Earned_Broker_Fee",
            "Carrier_Name": "@Carrier_Name",
            "Carrier_Address": "@Carrier_Address",
            "Carrier_City": "@Carrier_City",
            "Carrier_Region": "@Carrier_Region",
            "Carrier_Postal_Code": "@Carrier_Postal_Code",
            "Carrier_Country": "@Carrier_Country"
        }
        
        # Adding the policy fields to the JSON
        for data_key, xml_key in policy_fields.items():
            if data_key in endorsement_data and endorsement_data[data_key] is not None:
                request_data["Request"]["Data"]["APQuoteInfo"]["PolicyInfo"]["Policy"][xml_key] = str(endorsement_data[data_key])

        # Convert the dictionary to JSON format
        return json.dumps(request_data, indent=4)
    
    def process_endorsement_quote_response(self,response_text):
        """
        Parses the JSON response from the ImportAPQuote API.
        Extracts payment terms and decodes the PFA document from base64.
        
        :param response_text: The raw JSON string response from the API
        :return: A dictionary containing quote data and decoded PFA content
        """
        try:
            response_dict = json.loads(response_text)
        except json.JSONDecodeError as e:
            # Handle error if response is not a valid JSON string
            raise ValueError(f"Invalid JSON response: {e}")

        # Now safely access the dictionary contents
        data = response_dict.get("Data", {})
        ap_quote_info = data.get("APQuoteInfo", {})

        first_payment_due_str = self.effective_date  # This will be assigned from your date field

        if first_payment_due_str:
            try:
                # Convert the date string (MM/DD/YYYY) to datetime object
                parsed_date = datetime.strptime(first_payment_due_str, "%m/%d/%Y")
                # Reformat it to YYYY-MM-DD
                first_payment_due_formatted = parsed_date.strftime("%Y-%m-%d")
                print(f"Formatted First Payment Due Date: {first_payment_due_formatted}")
            except ValueError as ve:
                print(f"Date Parsing Error: {ve}")
                first_payment_due_formatted = None
        else:
            print("First payment due date is missing.")
            first_payment_due_formatted = None

        quote_terms = {
            "due_at_signing" :  ap_quote_info.get("DownPayment"),
            "amount_financed":  ap_quote_info.get("AmountFinanced"),
            "number_of_payments" : ap_quote_info.get("NumberOfInstallments"),
            "payment_amount" : ap_quote_info.get("InstallmentAmount"),
            'first_payment_due': first_payment_due_formatted,
            'effective_apr': ap_quote_info.get("APR"),
            }

        pfa_base64 = data.get("PFA")  # Assuming PFA is directly under APQuoteInfo
        pfa_binary = None
        if pfa_base64:
            print(pfa_base64,"pfa_base64")
            try:
                # Decode the Base64 PFA content
                pfa_binary = base64.b64decode(pfa_base64)
                print(f"Decoded PFA Length: {len(pfa_binary)} bytes")
            except Exception as e:
                print(f"Failed to decode PFA: {e}")
                pfa_binary = None

        quote_data = {
            'provider_uid': self.provider.provider_uid,
            'accepted': True,
            'quote_number': self.quote_id,   
            'quote_id': self.quote_id,
            'quote_terms': quote_terms,
            'external_identifiers': {
                'importId': "",
                'QuoteNumber': self.quote_id,
            }
        }

        if pfa_binary:
            quote_data['pfa_binary'] = pfa_binary

        return quote_data