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
from app.utils.api_log_decorator import log_api_call


class FirstLinkPaymentService:
    
    def __init__(self, db: Session, application=None, payment=None):
        self.db = db
        self.application = application
        self.payment = payment
        self.provider = self.db.query(Provider).filter(Provider.provider_uid == Constants.PROVIDER_FIRSTLINK).first()
    
    @log_api_call(api_name="FirstLink")
    async def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        url = os.environ.get("PROVIDERS_FIRSTLINK_API_BASE_URL") + "/ExternalServices/WS/" + endpoint
        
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

        response_data = response.json()
        if ('IsSuccessful' in response_data and not response_data["IsSuccessful"]) or response_data.get("Errors"):
            raise GeneralException(status_code=500, detail=response_data.get("Errors", "Error in FirstLink API"))
        
        return response
        
    async def make_payment(self, payment_values):
        transaction_id = None
        # We will be handling credit card payments on a widget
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

        body_data = self.get_pbsapi_body_data(data, "CreateBankPayment")
        
        response = await self.make_api_request(
            method="POST", 
            endpoint="Common/AccountServices.svc/REST/PBSAPI", 
            body_data=body_data, 
            headers=headers
        )
        response_data = response.json()
        
        return {
            "success": True,
            "transaction_id": response_data["Data"]["ReferenceNumber"]
        }
    
    async def push_invoice_receipt(self, data):
        return {
            "success": True,
            "message": "No need to push invoice receipt to FIRSTLink"
        }
    
    async def setup_autopay(self, payment_values):
        schedule_id = None
        # We will be handling credit card payments on a widget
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
    
        await self.make_api_request(
            method="POST", 
            endpoint="Common/AccountServices.svc/REST/PBSAPI", 
            body_data=body_data, 
            headers=headers
        )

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
            response = await self.make_api_request(
                method="POST", 
                endpoint=endpoint, 
                body_data=body_data, 
                headers=headers
            )
            response_data = response.json()
            account_number = response_data["Data"][0]["AccountNumber"]
            
            endpoint = "First/FirstService.svc/GetCustomerAccountInfo"
            body_data["accountNumber"] = account_number
            response = await self.make_api_request(
                method="POST", 
                endpoint=endpoint, 
                body_data=body_data, 
                headers=headers
            )
            response_data = response.json()
            fee = response_data["AccountInformation"]["EPaymentProcessingFee"]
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
        for policy in self.application.policies:
            intermediary_uid = policy.intermediary.uid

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
    
    async def process_quote(self, quote_id, dp_amount=0, collected_amount=0):
        provider_service = FirstLinkService(self.db, self.provider)
        await provider_service.process_quote(quote_id, dp_amount, collected_amount)
        
        return True