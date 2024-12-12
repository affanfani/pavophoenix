import os
import requests
from fastapi import HTTPException
from decimal import Decimal
from app.utils.exceptions import GeneralException


class OneIncService:
    
    def __init__(self, application=None, payment=None):
        self.application = application
        self.payment = payment
        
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

        if response.status_code != 200:
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"])    

        return response
        
    def make_payment(self, amount, fee, token, headers, application_account_number, application_quote_number):

        transaction_id = None
        schedule_id = None
        
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_payment":
            total_amount = float(amount + Decimal(fee))
            body_data = {
                "Save": False,
                "Amount": total_amount,
                "Token": token,
                "ClientReferenceData": {}
            }

            if self.payment.notes:
                body_data["ClientReferenceData"]["ClientReferenceData4"] = self.payment.notes

            if self.payment.payment_method == "CC":
                endpoint = "CreditCard/Charge"
            elif self.payment.payment_method == "ACH":
                endpoint = "Eft/Debit"
                
            response = self.make_api_request("POST", endpoint, body_data, headers=headers)
            transaction_id = response.json()["transactionId"]

        ## need to test this separately
        elif self.payment.payment_type == "recurring_scheduled":
            body_data = {
                "emailAddress": self.application["insured"]["contact"]["email"],
                "publicTokenId": token,
                "attributeValues": {
                    "paymentType": "installment",
                    "accountNumber": self.application["quotes"][0]["accountNumber"],
                    "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
                }
            }
            response = self.api.make_request("POST", "/autoPay", body_data, headers=headers)
            schedule_id = response.json()["scheduleId"]
            
        return transaction_id, schedule_id

    def create_token(self):
        body_data = {
            "ClientReferenceData": {}
        }
        if self.payment.payment_method == "ACH":
            body_data["EftDetails"] = {
                "RoutingNumber": self.payment.bank_account.routing_number,
                "AccountNumber": self.payment.bank_account.account_number,
                "CustomerName": self.payment.bank_account.account_holder,
            }
            endpoint = "EFT"
        elif self.payment.payment_method == "CC":
            body_data["CreditCard"] = {
                "ExpirationYear": self.payment.credit_card.expiration_year,
                "ExpirationMonth": self.payment.credit_card.expiration_month,
                "Holder": {
                    "Name": self.payment.credit_card.account_holder
                },
                "Number": self.payment.credit_card.card_number,
                "ValidationValue": self.payment.credit_card.cvc
            }
            endpoint = "CreditCard"

        # According to payment type send body data attributeValues
        if self.payment.payment_type == "down_payment":
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["quoteNumber"]
        elif self.payment.payment_type == "monthly_payment" and self.application['status'] == "pendingApproval":
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["quoteNumber"]
        else:
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["accountNumber"]
        
        headers = self.get_headers()
        endpoint = endpoint + "/Save"
        response = self.make_api_request("POST", endpoint, body_data, headers)
        
        token = response.json()["token"]
        
        return token

    async def get_transaction_fees(self, amount):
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
