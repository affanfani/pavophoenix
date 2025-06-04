import os
import requests

from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.models.provider.provider import Provider
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.services.providers.firstlink import FirstLinkService
from app.utils.constants import Constants
from app.utils.exceptions import GeneralException
from datetime import datetime

from app.utils.slack import Slack


class FirstLinkPaymentService:
    
    def __init__(self, db: Session, application=None, payment=None):
        self.db = db
        self.application = application
        self.payment = payment

        print("FirstLinkPaymentService initialized for application",  self.application)
        
    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):

        url = os.environ.get("PROVIDERS_FIRSTLINK_API_BASE_URL") + "/ExternalServices/WS/" + endpoint
        
        print("FirstLinkPaymentService - make_api_request - url: ", url)
        
        if method == "POST":
            response = requests.post(url, json=body_data, headers=headers)
        elif method == "GET":
            response = requests.get(url, headers=headers)
        elif method == "GETB":
            response = requests.get(url, headers=headers, json=body_data)
        elif method == "PATCH":
            response = requests.patch(url, headers=headers, json=body_data)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers)
        else:
            raise HTTPException(status_code=400, detail="Invalid HTTP method")

        print("FirstLinkPaymentService - make_api_request - response: ", response.json())
        if ('IsSuccessful' in response.json() and not response.json()["IsSuccessful"]) or response.json()["Errors"]:
            raise GeneralException(status_code=500, detail=response.json()["Errors"])    

        return response
        
    async def make_payment(self, payment_values):

        transaction_id = None
        # we will be handling credit card payments on a widget
        if payment_values["payment_method"] != "ACH":
            return transaction_id
        
        headers = {
            'Content-Type': 'text/plain'
        }

        timestamp = datetime.now().strftime("%m/%d/%Y %I:%M %p %Z")
        data = {
            "QuoteNumber": payment_values["account_number"],
            "PaymentAmount": payment_values["total_amount"],
            "ProcessingFee": payment_values["payer_fee"],
            "BankAccountNumber": payment_values["payment"].bank_account.account_number,
            "RoutingNumber": payment_values["payment"].bank_account.routing_number,
            "BankAccountType": "Checking",
            "CustomerIPAddress": payment_values["ip_address"],
            "CustomerAuthorizationAuditTrail": f"Timestamp: {timestamp}. IP Address: {payment_values['ip_address']}. User {payment_values['email_address']} submitted bank payment.",
            "WebsiteSource": "sub2.portal.pavoinsure.com"
        }

        print("FirstLinkPaymentService - make_payment - data: ", data)

        body_data = self.get_pbsapi_body_data(data, "CreateBankPayment")

        print("FirstLinkPaymentService - make_payment - body_data: ", body_data)
        
        response = self.make_api_request("POST", "Common/AccountServices.svc/REST/PBSAPI", body_data, headers=headers)
        print("FirstLinkPaymentService - make_payment - response: ", response.json())
        
        return {
            "success": True,
            "transaction_id": response.json()["Data"]["ReferenceNumber"]
        }
    
    async def push_invoice_receipt(self, data):
        return {
            "success": True,
            "message": "No need to push invoice receipt to FIRSTLink"
        }
    
    async def setup_autopay(self, payment_values):
        
        schedule_id = None
        # we will be handling credit card payments on a widget
        if payment_values["payment_method"] != "ACH":
            return schedule_id
        
        headers = {
            'Content-Type': 'text/plain'
        }
        
        data = {
            "AccountNumber": payment_values["account_number"],
            "BillingMethod": "ACH",
            "BankAccountNumber": payment_values["payment"].bank_account.account_number,
            "AccountType": "Checking",
            "RoutingCode": payment_values["payment"].bank_account.routing_number,
            "CustomerIPAddress": "Unable to Obtain",
            "CustomerAuthorizationAuditTrail": "This is the audit trail."
        }
        body_data = self.get_pbsapi_body_data(data, "UpdateBillingMethod")
    
        response = self.make_api_request("POST", "Common/AccountServices.svc/REST/PBSAPI", body_data, headers=headers)

        return schedule_id

    def create_token(self, payment, payment_values = None):
        return {
            "success": True,
            "message": "Token created successfully",
            "token": "token"
        }
    
    def validate_token(self, token):
        return True

    async def get_transaction_fees(self, provider_short_name = None, amount = 0, is_quote = True):
        is_quote = True
        
        print("FirstLinkPaymentService - get_transaction_fees - amount: ", amount)
        print("FirstLinkPaymentService - get_transaction_fees - is_quote: ", is_quote)
        print("FirstLinkPaymentService - application",  self.application)

        return {
            "achPayerFee": 0,
            "creditCardPayerFee": round(float(amount) * float(0.03), 2)
        }
        
        credentials = self.get_credential()

        if is_quote or not credentials:
            return {
                "achPayerFee": 0,
                "creditCardPayerFee": round(float(amount) * float(0.03), 2)
            }
        else:       
            endpoint = "First/FirstService.svc/CustomerAccountSearch"
            headers = {
                'Content-Type': 'application/json'
            }
            body_data = {
                "authInfo":{
                    "UserName": credentials.username,
                    "Password": credentials.password,
                    "PortfolioCode": "900",
                    "UserType": "Entity"
                }
            }
            response = self.make_api_request("POST", endpoint, body_data=body_data, headers=headers)
            account_number = response.json()["Data"][0]["AccountNumber"]
            
            endpoint = "First/FirstService.svc/GetCustomerAccountInfo"
            body_data["accountNumber"] = account_number
            response = self.make_api_request("POST", endpoint, body_data=body_data, headers=headers)
            fee = response.json()["AccountInformation"]["EPaymentProcessingFee"]
            return {
                "achPayerFee": fee,
                "creditCardPayerFee": round(float(amount) * float(0.03), 2)
            }
    
    def get_pbsapi_body_data(self, data, action):
        credentials = self.get_credential()

        if not credentials:
            slack_util = Slack()
            slack_message = f"No credentials found for First Link: {self.application.application_uid}"
            slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        return {
            "Request": {
                "Authentication": {
                    "UserName": credentials.username,
                    "Password": credentials.password,
                    "PortfolioCode": "900",
                    "UserType": "Entity"
                },
                "Action": action,
                "Data": data
            }
        }

    def get_credential(self):
        print('Get Credential for First Link')
        
        is_dict = True
        if "policies" in self.application:
            policies = self.application["policies"]
        else:
            policies = self.application.policies
            is_dict = False
        
        for policy in policies:
            if is_dict:
                for intermediary in policy["intermediaries"]:
                    intermediary_uid = intermediary["uid"]
                    break
            else:
                intermediary_uid = policy.intermediary.uid

            credentials = (
                self.db.query(ProviderIntermediary)
                .filter(
                    ProviderIntermediary.intermediary_uid == intermediary_uid,
                    ProviderIntermediary.provider_uid == Constants.PROVIDER_FIRSTLINK,
                    ).first()
                )
            
            if credentials:
                return credentials
            
        return None 
    
    async def process_quote(self, quote_id, dp_amount=0, collected_amount=0):
        
        print(f"PaymentService - Processing quote for FirstLink: {quote_id} ({dp_amount})")
        provider = self.db.query(Provider).filter(Provider.provider_uid == Constants.PROVIDER_FIRSTLINK).first()
        
        provider_service = FirstLinkService(self.db, provider)
        await provider_service.process_quote(quote_id, dp_amount, collected_amount)
        
        return True