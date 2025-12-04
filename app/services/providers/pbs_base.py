import os, re, base64, html, aiohttp

from pydantic import BaseModel
from typing import List, Type, Dict, Any, Optional
from datetime import datetime
from sqlalchemy import func
from sqlalchemy.orm import Session

from lxml import etree

import xml.etree.ElementTree as ET

from app.models.application.application_payment import ApplicationPayment
from app.models.application.quote import Quote
from app.schemas.provider.pbs import PolicyDTO
from app.services.agency import AgencyService
from app.utils.slack import Slack
from app.services.providers.provider_contract import ProviderContract
from app.schemas.provider.pbs import AuthenticationDTO

from app.core.log import logger

class PBSBaseService(ProviderContract):
    slack_util = Slack()
    quote_request_schema: Optional[Type[BaseModel]] = None
    quote_action: Optional[str] = None

    def __init__(self, db: Session, provider):
        super().__init__(db, provider)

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
                'PortfolioCode': os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper()),
                'UserType': 'Entity'
            }
            
        return auth_header_data
    
    async def generate_body_data(self, method: str = 'SubmitQuote',down_payment_perc: int = 20,monthly_installments: int = 9):
        """
        Generates the XML body data for the request to the FirstLink API.

        Args:
            method (str): The method to be used for the request, e.g., 'SubmitQuote'.

        Returns:
            str: The XML body data for the request.

        Raises:
            None.
        """

        if method == 'SubmitQuote' or method == 'QuoteInfo':
            quote = await self.generate_quote_data(down_payment_perc = down_payment_perc, monthly_installments = monthly_installments)
            xml_body_data = self.create_request_xml(quote)
        elif method == 'GetQuoteByID':
            quote = await self.generate_quote_id_data()
            xml_body_data = self.create_request_xml(quote, method='GetQuoteByID')

        return xml_body_data
    
    async def generate_quote_data(self,down_payment_perc: int = 20,monthly_installments: int = 10):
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

            if policy.intermediary and policy.intermediary.uid != "0":
                
                provider_intermediary = self.get_intermediary(policy)
                
                if "SearchCode" in provider_intermediary:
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
                "Financed_Broker_Fee": str(broker_fee),
                "Down_Payment_Percent": f"{down_payment_perc:.2f}",
                "Number_Of_Installments": str(monthly_installments)
            }
        else:
            terms_info = {
                "Earned_Broker_Fee": str(broker_fee),
                "Down_Payment_Percent": f"{down_payment_perc:.2f}",
                "Number_Of_Installments": str(monthly_installments)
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

        logger.debug("Quote Data", extra={"pbs_data":pbs_data})
        
        return self.quote_request_schema(**pbs_data)
    
    def check_payments(self, payments: List[Any], quote: Quote):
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
            # Iterate through each Payment element
            for payment in payments:
                date = payment.get('DateEntered', '1/1/1970')
                payment_type = payment.get('Type', 'Unknown')
                raw_amount = payment.get("Amount", "0.0")
                clean_amount = re.sub(r"[^\d.]", "", str(raw_amount))  
                amount = float(clean_amount)
                source = payment.get('Source', 'Unknown')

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

                        slack_message = f"PBS - Payment automatically added for Application ID {application_id} on date {date} for ${amount}"
                        self.slack_util.send_message(slack_message, "#portal-accepted-quotes")
                        
                    else:
                        logger.info(f"Payment already exists for application {application_id} on Date: {date}, Amount: {amount}")
        
        except Exception as e:
            logger.error(f"An unexpected error occurred while processing payments: {e}")
    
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
            
            slack_message = f"Could not find the {method} content in the response."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        
        return {
            "Successful": is_successful,
            "Data": data_result
        }
    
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
        
        logger.info("quote obtenido", extra={"quote_number": quote_number})
        if not quote:
            logger.error(f"No Quote found for Quote Number: {quote_number}")
            return None

        agency_cred = self.get_credential_by_quote(quote)
        logger.info("agency_cred", extra={
            "username": agency_cred.username, 
            "password": agency_cred.password, 
            "short_name": self.provider.short_name,
            "quote_action": self.quote_action,
            "portfolio_code": os.environ.get(f"PROVIDERS_{self.sanitize_provider_short_name(self.provider.short_name)}_PORTFOLIO_CODE".upper())
            })
        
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
                <Action>{self.quote_action}</Action>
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
                            logger.info("Quote Details Retrieved", extra={"return_data": return_data})
                            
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
            logger.error("An unexpected error occurred while getting quote details", extra={"error": str(e)})
            slack_message = f"Get Quote Details for quoteID: {quote_number} failed with exception: {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
    
    
    def sanitize_provider_short_name(self, short_name: str) -> str:
        return re.sub(r'\W+', '_', short_name).upper()
    
    # Methods to create the XML data
    # ========================================

    def create_xml_element(self, tag, text=None, nsmap=None, **attributes):
        element = etree.Element(tag, nsmap=nsmap, **attributes)
        if text:
            element.text = text
        return element
    
    def model_to_xml(self, model: BaseModel, root: etree.Element, namespace_prefix=None) -> etree.Element:
        def get_tag(field_name, field_value):
            tag = "E-Mail" if field_name == 'E_Mail' else field_name
            if namespace_prefix and (isinstance(field_value, BaseModel) or isinstance(field_value, list) or field_name == 'Policy_Count'):
                tag = f"{{TemporaryQuote}}{tag}"
            return tag

        def should_skip(field_value):
            if field_value is None:
                return True
            if isinstance(field_value, str) and not field_value.strip():
                return True
            if isinstance(field_value, list) and not field_value:
                return True
            return False

        for field_name, field_value in model:
            if should_skip(field_value):
                continue

            tag = get_tag(field_name, field_value)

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
                root.set(tag, str(field_value))
        return root
    
    def get_intermediary_code(self, policy):
        Code = self.get_intermediary(policy)
        logger.info("Get intermediary code", extra={"Intermediary_code": Code})
        return {
            'GA_Code': Code['SearchCode']
        }
    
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
    