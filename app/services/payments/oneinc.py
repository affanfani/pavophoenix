import os
import requests
from fastapi import HTTPException
from decimal import Decimal
from app.utils.exceptions import GeneralException
from app.utils.api_log_decorator import log_api_call

class OneIncService:
    
    def __init__(self, application=None, payment=None):
        self.application = application
        self.payment = payment
    
    @log_api_call(api_name="OneInc")    
    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):

        url = os.environ.get("ONEINC_API_URL") + "/api/" + endpoint
        
        if body_data:
            body_data["AuthenticationKey"] = os.environ.get("ONEINC_PROCESSONE_AUTHENTICATION_KEY")
        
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

        print("One Inc API Request")
        print(response.status_code)
        print(response.json())
        
        return response
        
    async def make_payment(self, payment_values):

        transaction_id = None
        is_success = False
        message = ""

        headers = self.get_headers()
        
        body_data = {
            "Save": False,
            "Amount": payment_values["total_amount"],
            "Token": payment_values["token"],
            "ClientReferenceData": {}
        }

        if "notes" in payment_values:
            body_data["ClientReferenceData"]["ClientReferenceData4"] = payment_values["notes"]

        if payment_values["payment_method"] == "CC":
            endpoint = "CreditCard/Charge"
        elif payment_values["payment_method"] == "ACH":
            endpoint = "Eft/Debit"
            
        response = self.make_api_request("POST", endpoint, body_data, headers=headers)
        if response.status_code == 200:
            transaction_id = response.json()["transactionId"]
            is_success = True
        else:
            message = response.json()["message"]
 
        return {
            "success": is_success,
            "transaction_id": transaction_id,
            "message": message
        }
    
    async def push_invoice_receipt(self, data):
        return {
            "success": True,
            "message": "No need to push invoice receipt to One Inc"
        }
    
    async def setup_autopay(self, payment_values):
        
        schedule_id = None
        is_success = False
        message = ""

        headers = self.get_headers()
        
        body_data = {
            "emailAddress": self.application["insured"]["contact"]["email"],
            "publicTokenId": payment_values["token"],
            "attributeValues": {
                "paymentType": "installment",
                "accountNumber": self.application["quotes"][0]["accountNumber"],
                "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
            }
        }
        response = self.make_api_request("POST", "/autoPay", body_data, headers=headers)
        if response.status_code == 200:
            schedule_id = response.json()["scheduleId"]
            is_success = True
        else:
            message = response.json()["message"]
 
        return {
            "success": is_success,
            "schedule_id": schedule_id,
            "message": message
        }

    def create_token(self, payment, payment_values = None):
        
        token = None
        is_success = False
        message = ""

        body_data = {
            "ClientReferenceData": {}
        }
        if payment.payment_method == "ACH":
            body_data["EftDetails"] = {
                "RoutingNumber": payment.bank_account.routing_number,
                "AccountNumber": payment.bank_account.account_number,
                "CustomerName": payment.bank_account.account_holder,
            }
            endpoint = "EFT"
        elif payment.payment_method == "CC":
            body_data["CreditCard"] = {
                "ExpirationYear": payment.credit_card.expiration_year,
                "ExpirationMonth": payment.credit_card.expiration_month,
                "Holder": {
                    "Name": payment.credit_card.account_holder
                },
                "Number": payment.credit_card.card_number,
                "ValidationValue": payment.credit_card.cvc
            }
            endpoint = "CreditCard"

        body_data["ClientReferenceData"]["ClientReferenceData1"] = payment_values["account_number"]
        
        headers = self.get_headers()
        endpoint = endpoint + "/Save"
        response = self.make_api_request("POST", endpoint, body_data, headers)
        
        if response.status_code == 200:
            is_success = True
            token = response.json()["token"]
        else:
            message = response.json()["message"]
            
        return {
            "success": is_success,
            "token": token,
            "message": message
        }
    
    def validate_token(self, token):
        return True

    async def get_transaction_fees(self, provider_short_name = None, amount = 0, is_quote = True):
        headers = self.get_headers()
        body = {
            "Amount": float(amount)
        }
        response_cc = self.make_api_request("POST", "CreditCard/GetConvenienceFee", body, headers)
        response_ach = self.make_api_request("POST", "EFT/GetConvenienceFee", body, headers)

        final_response = {
            "creditCardPayerFee": response_cc.json()["convenienceFee"],
            "achPayerFee": response_ach.json()["convenienceFee"]
        }
        return final_response
    
    def get_headers(self):
        return {
            'Content-Type': 'application/json'
        }
