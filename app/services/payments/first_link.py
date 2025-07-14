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

from app.core.log import logger


class FirstLinkPaymentService:
    
    def __init__(self, db: Session, application=None, payment=None):
        self.db = db
        self.application = application
        if "uid" in self.application:
            self.application_uid = self.application["uid"]
        else:
            self.application_uid = self.application.uid if self.application else None
        self.payment = payment

        logger.info("Initializing FirstLinkPaymentService for application", extra={"application_uid": self.application_uid if self.application else "N/A"})
        
    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        """
        Makes an API request to the FirstLink service.

        Args:
            method (str): The HTTP method to use for the request (e.g., "POST", "GET", "PATCH", "DELETE").
            endpoint (str): The specific endpoint to which the request will be sent.
            body_data (dict, optional): The data to be sent in the body of the request. Defaults to None.
            headers (dict, optional): The headers to include in the request. Defaults to None.

        Returns:
            response: The response object from the API request, which contains the status code and JSON data.

        Raises:
            HTTPException: If the HTTP method is invalid or if the request fails.
            GeneralException: If the response indicates an unsuccessful operation or contains errors.
        """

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
        
        logger.info("FirstLink API request made")
        logger.info(f"method: {method}")
        logger.info(f"url: {url}")
        logger.info(f"status_code: {response.status_code}")
        logger.info(f"response: {response.json() if response.content else 'No content'}")
        logger.info(f"body_data: {body_data}")
        logger.info(f"headers: {headers}")

        if ('IsSuccessful' in response.json() and not response.json()["IsSuccessful"]) or response.json()["Errors"]:
            raise GeneralException(status_code=500, detail=response.json()["Errors"])    

        return response
        
    async def make_payment(self, payment_values):
        """
        Process an ACH payment using the FirstLink service.

        Args:
            payment_values (dict): A dictionary containing the payment details, including:
                - account_number: The account number associated with the payment.
                - total_amount: The total amount to be paid.
                - payer_fee: The fee to be paid by the payer.
                - payment: An object containing bank account details.
                - ip_address: The IP address of the customer making the payment.
                - email_address: The email address of the customer.

        Returns:
            dict: A dictionary containing the transaction ID if the payment is successful, or None if the payment method is not ACH.

        Raises:
            None
        """

        transaction_id = None
        
        # We only process ACH payments.  CC payments are handled on the Frontend through a widget.
        if payment_values["payment_method"] != "ACH":
            return transaction_id
        
        headers = {
            'Content-Type': 'text/plain'
        }

        timestamp = datetime.now().strftime("%m/%d/%Y %I:%M %p %Z")
        data = {
            "PaymentAmount": payment_values["total_amount"] - payment_values["payer_fee"],
            "ProcessingFee": payment_values["payer_fee"],
            "BankAccountNumber": payment_values["payment"].bank_account.account_number,
            "RoutingNumber": payment_values["payment"].bank_account.routing_number,
            "BankAccountType": "Checking",
            "CustomerIPAddress": payment_values["ip_address"],
            "CustomerAuthorizationAuditTrail": f"Timestamp: {timestamp}. IP Address: {payment_values['ip_address']}. User {payment_values['email_address']} submitted bank payment.",
            "WebsiteSource": "sub2.portal.pavoinsure.com"
        }

        if payment_values["payment_type"] == "down":
            data["QuoteNumber"] = payment_values["account_number"]
        else:
            data["LoanNumber"] = payment_values["account_number"]

        logger.debug("FirstLink payment data", extra={"data": data})
        
        body_data = self.get_pbsapi_body_data(data, "CreateBankPayment")

        logger.debug("FirstLink get body data", extra={"body_data": body_data})
        
        response = self.make_api_request("POST", "Common/AccountServices.svc/REST/PBSAPI", body_data, headers=headers)
        
        logger.debug("FirstLink make payment response", extra={"response": response.json()})
        
        return {
            "success": True,
            "transaction_id": response.json()["Data"]["ReferenceNumber"]
        }
    
    async def push_invoice_receipt(self, data):
        """
        Dummy method.  We do not have to push invoice receipts to FirstLink.
        """
        
        return {
            "success": True,
            "message": "No need to push invoice receipt to FIRSTLink"
        }
    
    async def setup_autopay(self, payment_values):
        """
        Sets up autopay for the application using the FIRST service.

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

        # We only process ACH autopay.  CC autopay is handled on the Frontend through a widget.
        if payment_values["payment_method"] != "ACH":
            return {
                "success": True,
                "schedule_id": 0,
                "message": "Autopay scheduled through CC on Frontend"
            }
        
        headers = {
            'Content-Type': 'text/plain'
        }

        timestamp = datetime.now().strftime("%m/%d/%Y %I:%M %p %Z")
        data = {
            "AccountNumber ": payment_values["account_number"],
            "BillingMethod": "ACH",
            "BankAccountNumber": payment_values["token"].account_number,
            "RoutingCode": payment_values["token"].routing_number,
            "AccountType": "Checking",
            "CustomerIPAddress": payment_values["ip_address"],
            "CustomerAuthorizationAuditTrail": f"Timestamp: {timestamp}. IP Address: {payment_values['ip_address']}. User {payment_values['email_address']} setup Autopay for ACH."
        }

        logger.debug("FirstLink payment data", extra={"data": data})
        
        body_data = self.get_pbsapi_body_data(data, "UpdateBillingMethod")

        logger.debug("FirstLink get body data", extra={"body_data": body_data})
        
        response = self.make_api_request("POST", "Common/AccountServices.svc/REST/PBSAPI", body_data, headers=headers)
        
        logger.debug("FirstLink make payment response", extra={"response": response.json()})

        return {
            "success": True,
            "schedule_id": 0
        }

    def create_token(self, payment, payment_values = None):
        """
        Dummy method.  We do not have to create a token for FirstLink.
        """

        token = {}
        
        if payment.autopay:
            token = {
                "account_number": payment.bank_account.account_number,
                "routing_number": payment.bank_account.routing_number,
            }
        
        return {
            "success": True,
            "message": "Token created successfully",
            "token": token
        }
    
    def validate_token(self, token):
        """
        Dummy method.  We do not have to validate a token for FirstLink.
        """
        
        return True

    async def get_transaction_fees(self, provider_short_name = None, amount = 0, is_quote = True, account_number=None):
        """
        Get transaction fees for a given amount.

        Args:
            provider_short_name (str, optional): The short name of the provider. Defaults to None.
            amount (float): The amount for which to calculate the transaction fees.
            is_quote (bool): Whether the request is a quote or not. Defaults to True.
        
        Returns:
            dict: A dictionary containing the transaction fees, including:
                - achPayerFee: The ACH payer fee.
                - creditCardPayerFee: The credit card payer fee.
        Raises:
            None
        """
        
        # We override the is_quote parameter to True for FirstLink, because we only do quote payments right now.
        #is_quote = True
        
        credentials = self.get_credential()

        if is_quote or not credentials:
            return {
                "achPayerFee": 0,
                "creditCardPayerFee": round(float(amount) * float(0.03), 2)
            }
        else:       
            headers = {
                'Content-Type': 'application/json'
            }
            
            body_data = {
                "authInfo":{
                    "UserName": credentials.username,
                    "Password": credentials.password,
                    "PortfolioCode": "900",
                    "UserType": "Entity"
                },
                "accountNumber": account_number,
            }
            endpoint = "First/FirstService.svc/GetCustomerAccountInfo"
            
            response = self.make_api_request("POST", endpoint, body_data=body_data, headers=headers)
            
            fee = response.json()["AccountInformation"]["EPaymentProcessingFee"]
            
            return {
                "achPayerFee": fee,
                "creditCardPayerFee": round(float(amount) * float(0.03), 2)
            }
    
    def get_pbsapi_body_data(self, data, action):
        """
        Generate the body data for the PBSAPI request.

        Args:
            data (dict): The data to be included in the request.
            action (str): The action to be performed, such as "CreateBankPayment" or "UpdateBillingMethod".
        
        Returns:
            dict: A dictionary containing the request structure with authentication and action details.
        
        Raises:
            None
        """
        credentials = self.get_credential()

        if not credentials:
            slack_util = Slack()
            slack_message = f"No credentials found for First Link: {self.application_uid}"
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
        """
        Retrieve the credentials for the FirstLink provider from the database.
        Credentials for FirstLink are defined at the intermediary level,
        so we will look for the first intermediary in the policies of the application, that has credentials.

        Args:
            None
        
        Returns:
            ProviderIntermediary: The credentials for the FirstLink provider intermediary, or None if not found.
        
        Raises:
            None
        """
        
        # Because self.applicaiton can be either a dictionary or an object, we need to check its type.
        # depending on the type, we will access the policies attribute differently.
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
        """
        Process a quote for the FirstLink provider.
        This method will send a process quote request to the FirstLink service once DP and signature are collected.
        This will initiate the process to activate the account on FIRST's side.

        Args:
            quote_id (str): The unique identifier of the quote to be processed.
            dp_amount (float): The down payment amount for the quote. Defaults to 0.
            collected_amount (float): The amount collected from the customer. Defaults to 0.
        
        Returns:
            bool: True
        
        Raises:
            None
        """
        
        logger.info(f"Processing quote for FirstLink: {quote_id} with DP amount: {dp_amount} and collected amount: {collected_amount}")
        
        provider = self.db.query(Provider).filter(Provider.provider_uid == Constants.PROVIDER_FIRSTLINK).first()
        
        provider_service = FirstLinkService(self.db, provider)
        await provider_service.process_quote(quote_id, dp_amount, collected_amount)
        
        return True