import math
import os
import requests
import base64
import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from dateutil.relativedelta import relativedelta

from app.models.application.application_payment import ApplicationPayment

from app.utils.email import EmailQueue
from app.utils.exceptions import GeneralException

from app.core.log import logger

EPAY_RESPONSE_ENUM = [
    "GenericDecline", "Success", "DoNotHonor", "InvalidAccountNumber",
    "InsufficientFunds", "DeclineCvvFail", "ExceedsApprovalAmountLimit",
    "NoSuchIssuer", "InvalidPaymentType", "InvalidExpirationDate",
    "LostOrStolenCard", "ExpiredCard", "HardDuplicateTransaction",
    "InvalidToken", "InvalidAuthorization", "InvalidRoutingNumber",
    "SoftDuplicateTransaction", "CachedPaymentDataExpired", "PaymentMethodBlackListed"
]

class EPayService:
    
    def __init__(self, db: Session, application = None):
        self.db = db
        self.application_uid = application["uid"]
        self.application = application
        self.headers = None
        self.payment = None
        self.impersonationKey = None

    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        """
        Makes an API request to the EPay service.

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

        url = os.environ.get("EPAY_API_URL") + "/api/v1" + endpoint
        
        username = os.environ.get("EPAY_API_KEY")
        password = os.environ.get("EPAY_API_SECRET")

        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')

        self.headers = {
            'Authorization': f'Basic {encoded_credentials}',
        }

        if headers:
            for key, value in headers.items():
                self.headers[key] = value

        if method == "POST":
            response = requests.post(url, headers=self.headers, json=body_data)
        elif method == "GET":
            response = requests.get(url, headers=self.headers)
        elif method == "GETB":
            response = requests.get(url, headers=self.headers, json=body_data)
        elif method == "PATCH":
            response = requests.patch(url, headers=self.headers, json=body_data)
        elif method == "DELETE":
            response = requests.delete(url, headers=self.headers)
        else:
            raise HTTPException(status_code=400, detail="Invalid HTTP method")

        logger.debug(
            "EPay API Request",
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
        Processes a payment using the EPay service.

        Args:
            payment_values (dict): A dictionary containing the payment details, including:
                - payment_type (str): The type of payment ("down", "installment").
                - account_number (str): The account number associated with the payment.
                - postal_code (str): The postal code associated with the payment.
                - payer (str): The name of the payer.
                - total_amount (float): The total amount to be paid.
                - payer_fee (float): The fee to be paid by the payer.
                - token (str): The token ID for the payment.
                - notes (str, optional): Additional notes for the payment.

        Returns:
            dict: A dictionary containing the success status, transaction ID, and message of the operation.

        Raises:
            None
        """

        transaction_id = None
        is_success = False
        message = ""
        
        
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])

        attribute_values = {
            "paymentType": payment_values["payment_type"],
            "accountNumber": payment_values["account_number"],
            "postalCode": payment_values["postal_code"],
        }

        body_data = {
            "payer": payment_values["payer"],
            "amount": payment_values["total_amount"],
            "payerFee": payment_values["payer_fee"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "tokenId": payment_values["token"],
            "sendReceipt": True,
            "attributeValues": attribute_values
        }

        if "notes" in payment_values:
            body_data["comments"] = payment_values["notes"]
        
        logger.debug("EPay Payment Request", extra={"body_data": body_data})

        response = self.make_api_request("POST", "/transactions", body_data, headers=headers)
        if response.status_code == 201:
            is_success = True
            transaction_id = response.headers["Location"].split("/")[-1]
        else:
                error_response = response.json()
                logger.error("EPay Payment Error",extra={"status_code": response.status_code,"error_response": error_response})
                
                code = error_response.get("paymentResponseCode")
                
                if isinstance(code, int) and 0 <= code < len(EPAY_RESPONSE_ENUM):
                    message = EPAY_RESPONSE_ENUM[code]
                else:
                    message = "UnknownError"
        
        return {
            "success": is_success,
            "transaction_id": transaction_id,
            "message": message
        }
    
    async def push_invoice_receipt(self, data):
        """
        Pushes an invoice receipt to the EPay service.

        This method is used to send payment details to the EPay service after a payment has been made. 
        It will trigger pushing the payment to FinancePro, which will process the payment immediately and update the amount due on the account.

        Args:
            data (dict): A dictionary containing the payment details, including:
                - transaction_id (str): The ID of the transaction.
                - payer (str): The name of the payer.
                - emailAddress (str): The email address of the payer.
                - accountNumber (str): The account number associated with the payment.
                - paidAmount (float): The amount that has been paid.
                - paymentType (str): The type of payment (e.g., "down", "installment").
                - postalCode (str): The postal code associated with the payment.

        Returns:
            dict: A dictionary containing the success status and message of the operation.

        Raises:
            None
        """

        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])
        
        body_data = {
            "id": data["transaction_id"],
            "payer": data["payer"],
            "emailAddress": data["emailAddress"],
            "paidInvoices": [
                {
                    "id": data["accountNumber"],
                    "paidAmount": data["paidAmount"],
                    "attributeValues": {
                        "paymentType": data["paymentType"],
                        "accountNumber": data["accountNumber"],
                        "postalCode": data["postalCode"]
                    }
                }
            ],
            "attributeValues": {
                "paymentType": data["paymentType"],
                "accountNumber": data["accountNumber"],
                "postalCode": data["postalCode"]
            }
        }

        response = self.make_api_request("POST", "/invoices/payments", body_data, headers=headers)

        is_success = True
        message = "Invoice receipt pushed successfully"
        if response.status_code != 201:
            message = response.json()["message"]
            is_success = False
        
        return {
            "success": is_success,
            "message": message
        }
    
    async def setup_autopay(self, payment_values):
        """
        Sets up autopay for the application using the EPay service.

        Args:
            payment_values (dict): A dictionary containing the payment details, including:
                - payment_type (str): The type of payment ("down", "installment").
                - account_number (str): The account number associated with the payment.
                - postal_code (str): The postal code associated with the payment.
                - token (str): The token ID for the payment.

        Returns:
            dict: A dictionary containing the success status, schedule ID, and message of the operation.

        Raises:
            None
        """
        
        schedule_id = None
        is_success = False
        message=""
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])

        attribute_values = {
            "paymentType": payment_values["payment_type"],
            "accountNumber": payment_values["account_number"],
            "postalCode": payment_values["postal_code"],
        }
        
        body_data = {
            "emailAddress": self.application["insured"]["contact"]["email"],
            "publicTokenId": payment_values["token"],
            "attributeValues": attribute_values
        }

        
        response = self.make_api_request("POST", "/autoPay", body_data, headers=headers)
        if response.status_code == 201:
            is_success = True
            schedule_id = response.headers.get("Location").split('/')[-1]
        else:
            message = response.json()["message"]

        return {
            "success": is_success,
            "schedule_id": schedule_id,
            "message": message
        }

    def create_token(self, payment, body_data = None):
        """
        Creates a payment token using the EPay service.

        Args:
            payment (ApplicationPayment): An instance of ApplicationPayment containing the payment details.
            body_data (dict, optional): A dictionary containing additional data for the token creation. Defaults to None.

        Returns:
            dict: A dictionary containing the success status, token, and message of the operation.

        Raises:
            None
        """
        
        token = None
        is_success = False
        message=""
        
        body_data = {
            "payer": self.application["insured"]["contact"]["name"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "attributeValues": {}
        }

        if payment.payment_method == "ACH":
            body_data["bankAccountInformation"] = {
                "accountHolder": payment.bank_account.account_holder,
                "accountNumber": payment.bank_account.account_number,
                "routingNumber": payment.bank_account.routing_number,
                "accountType": payment.bank_account.account_type
            }
        elif payment.payment_method == "CC":
            body_data["creditCardInformation"] = {
                "accountHolder": payment.credit_card.account_holder,
                "cardNumber": payment.credit_card.card_number,
                "cvc": payment.credit_card.cvc,
                "month": payment.credit_card.expiration_month,
                "year": payment.credit_card.expiration_year,
                "postalCode": payment.credit_card.zip_code
            }
        
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])
        response = self.make_api_request("POST", "/tokens", body_data, headers)

        if response.status_code == 201:
            is_success = True
            token = response.headers["Location"].split("/")[-1]
        else:
            message = response.json()["message"]
            
        return {
            "success": is_success,
            "token": token,
            "message": message
        }

    
    def validate_token(self, token):
        """
        Validates a payment token using the EPay service.

        Args:
            token (str): The token ID to be validated.

        Returns:
            bool: True if the token is valid, False otherwise.

        Raises:
            GeneralException: If the API request fails or the token is invalid.
        """
        
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])
        
        response = self.make_api_request("GET", f"/tokens/{token}", headers=headers)
        if response.status_code != 200:
            raise GeneralException(status_code=response.status_code, detail="Something went wrong with the payment validation")
        
        return True

    async def get_transaction_fees(self, provider_short_name, amount, is_quote = True, account_number=None):
        """
        Retrieves transaction fees for a given amount from the EPay service.

        Args:
            provider_short_name (str): The short name of the payment provider.
            amount (float): The amount for which to retrieve transaction fees.
            is_quote (bool, optional): Whether the request is for a quote. Defaults to True.

        Returns:
            dict: A dictionary containing the transaction fees and other related information.

        Raises:
            None
        """
        
        headers = self.get_headers(provider_short_name)
        
        url = f"/transactionFees?amount={amount}"
        if provider_short_name == "capital":
            account_number = self.application["quotes"][0]["quoteNumber"]
            
            postal_code = self.application["insured"]["addresses"]["risk"]["zip"]
            url += f"&paymentType=down&accountNumber={account_number}&postalCode={postal_code}"

        response = self.make_api_request("GET", endpoint=url, headers=headers)
        return response.json()
    
    def get_headers(self, provider_short_name):
        """
        Retrieves the headers required for making API requests to the EPay service.

        To make API requests to the EPay service, this method retrieves the impersonation account key from environment variables based on the provided payment provider's short name.
        With this impersonation key, we can accept payments on behalf of the Finance Company, who are the ones that provide us with this impersonation key.

        Without the impersonation key, payments would not be processed correctly.  They would not fail, but also not end up crediting the Finance Company account.

        Args:
            provider_short_name (str): The short name of the payment provider.

        Returns:
            dict: A dictionary containing the headers for the API request, including the impersonation account key if available.

        Raises:
            None
        """
        
        headers = None
        
        if self.impersonationKey is None:
            key = "EPAY_" + provider_short_name.upper() + "_KEY"
            self.impersonationKey = os.environ.get(key)
            
        if not self.impersonationKey is None:
            headers = {
                "impersonationAccountKey": self.impersonationKey
            }
        
        return headers