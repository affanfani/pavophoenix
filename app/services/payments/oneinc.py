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
            response = requests.post(url, headers=headers, json=body_data)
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

        return response
        
    def make_payment(self, amount, fee, token, headers):
        
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_payment":
            total_amount = amount + Decimal(fee)
            body_data = {
                "Save": False,
                "Amount": total_amount,
                "Token": token,
                "ClientReferenceData": {}
            }

            if self.payment.notes:
                body_data["ClientReferenceData"]["ClientReferenceData4"] = self.payment.notes

            if self.payment.payment_method == "CC":
                endpoint = "Eft/Debit"
            elif self.payment.payment_method == "ACH":
                endpoint = "CreditCard/Charge"
                
            response = self.make_api_request("POST", endpoint, body_data, headers=headers)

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

        return response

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
            type = "EFT"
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
            type = "CreditCard"

        # According to payment type send body data attributeValues
        if self.payment.payment_type == "down_payment":
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["quoteNumber"]
        elif self.payment.payment_type == "monthly_payment" and self.application['status'] == "pendingApproval":
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["quoteNumber"]
        else:
            body_data["ClientReferenceData"]["ClientReferenceData1"] = self.application["quotes"][0]["accountNumber"]
        
        headers = self.get_headers()
        endpoint = type + "/Save"
        response = self.make_api_request("POST", endpoint, body_data, headers)

        if response.status_code != 201:
            print(f"Token Error")
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"])
        
        token = response.json()["token"]
        
        return token

    async def get_transaction_fees(self, amount):
        headers = self.get_headers()
        endpoint = "/CreditCard" if self.payment.payment_method == "CC" else "/EFT"
        body = {
            "Amount": amount
        }
        response = self.make_api_request("POST", endpoint+"/GetConvenienceFee", body, headers)
        return response.json()["convenienceFee"]
    
    def get_headers(self):
        return {
            "accept": "application/json",
            "content-type": "application/json"
        }
