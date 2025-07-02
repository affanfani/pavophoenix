import os
import requests
from fastapi import HTTPException
from decimal import Decimal
from app.utils.exceptions import GeneralException

from app.core.log import logger

class OneIncService:
    
    def __init__(self, application=None, payment=None):
        self.application = application
        self.payment = payment
        
    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        """
        Makes an API request to the OneInc payment service.

        Args:
            method (str): The HTTP method to use for the request (e.g., "POST", "GET", "PATCH", "DELETE").
            endpoint (str): The specific endpoint to which the request will be sent.
            body_data (dict, optional): The data to be sent in the body of the request. Defaults to None.
            headers (dict, optional): The headers to include in the request. Defaults to None.

        Returns:
            response: The response object from the API request, which contains the status code and JSON data.

        Raises:
            HTTPException: If the HTTP method is invalid or if the request fails.
        """

        url = os.environ.get("ONEINC_API_URL") + "/api/" + endpoint
        
        # This AuthenticationKey is linking the payments to the OneInc account of the Financing Company.
        # That way all payments made with this key will be credited to the OneInc account of that Financing Company.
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

        logger.debug(
            "One Inc API Request",
            extra={
                "method": method,
                "url": url,
                "headers": self.headers,
                "body_data": body_data,
                "status_code": response.status_code,
                "response": response
            }
        )
        
        return response
        
    async def make_payment(self, payment_values):
        """
        Processes a payment using the OneInc service.

        Args:
            payment_values (dict): A dictionary containing the payment details, including:
                - total_amount (float): The total amount to be paid.
                - token (str): The token ID for the payment.
                - notes (str, optional): Additional notes for the payment.
                - payment_method (str): The payment method to be used (e.g., "CC" for credit card, "ACH" for bank transfer).

        Returns:
            dict: A dictionary containing the success status, transaction ID, and message of the operation.

        Raises:
            None
        """
        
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
        """
        Dummy method.  We do not have to push invoice receipts to OneInc.
        """
        
        return {
            "success": True,
            "message": "No need to push invoice receipt to One Inc"
        }
    
    async def setup_autopay(self, payment_values):
        """
        Sets up autopay for the application using the OneInc service.

        Args:
            payment_values (dict): A dictionary containing the payment details, including:
                - token (str): The token ID for the payment.

        Returns:
            dict: A dictionary containing the success status, schedule ID, and message of the operation.

        Raises:
            None
        """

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
        """
        Creates a payment token using the OneInc service.

        Args:
            payment (ApplicationPayment): An instance of ApplicationPayment containing the payment details.
            payment_values (dict, optional): A dictionary containing additional payment details, such as account number.

        Returns:
            dict: A dictionary containing the success status, token, and message of the operation.

        Raises:
            None
        """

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

        # This will be used to link the payment to the correct Financing Account (quote or account)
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
        """
        Dummy method.  We do not have to validate a token for OneInc.
        """
        
        return True

    async def get_transaction_fees(self, provider_short_name = None, amount = 0, is_quote = True, account_number=None):
        """
        Retrieves transaction fees for a given amount from the OneInc service.

        Args:
            provider_short_name (str): The short name of the payment provider.
            amount (float): The amount for which to retrieve transaction fees.
            is_quote (bool, optional): Whether the request is for a quote. Defaults to True.

        Returns:
            dict: A dictionary containing the transaction fees.

        Raises:
            None
        """
        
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
        """
        Retrieves the headers required for making API requests to the OneInc service.

        Args:
            None

        Returns:
            dict: A dictionary containing the headers for the API request.

        Raises:
            None
        """
        
        return {
            'Content-Type': 'application/json'
        }