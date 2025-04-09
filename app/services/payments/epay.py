import math
import os
import requests
import base64

from fastapi import HTTPException
from sqlalchemy.orm import Session
from datetime import datetime
from dateutil.relativedelta import relativedelta

from app.models.application.application_payment import ApplicationPayment

from app.utils.email import EmailQueue
from app.utils.exceptions import GeneralException
from app.utils.api_log_decorator import log_api_call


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

    @log_api_call(api_name="Epay")
    def make_api_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        
        url = os.environ.get("EPAY_API_URL") + "/api/v1" + endpoint
        print("URL: ", url)
        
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

        print("Response: ", response)
        print("Status Code: ", response.status_code)
        return response
    
    async def make_payment(self, payment_values):
        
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
        
        print("Pushing Payment ePay: ", body_data)
        response = self.make_api_request("POST", "/transactions", body_data, headers=headers)
        if response.status_code == 201:
            is_success = True
            transaction_id = response.headers["Location"].split("/")[-1]
           
            
        else:
                error_response = response.json()
                print (error_response,"The error we are getting")
                code = error_response.get("paymentResponseCode")
                if isinstance(code, int) and 0 <= code < len(EPAY_RESPONSE_ENUM):
                    message = EPAY_RESPONSE_ENUM[code]
                else:
                    message = "UnknownError"

        
        env = os.environ.get("ENV")
        if env is None:
            print("Warning: ENV variable not set. Assuming default value LOCAL.")
            env = "local"
        
        if self.application["quotes"][0]["providerShortName"] == "agile":
            # send email to accounting@agile-pf.com
            if payment_values["payment_type"] == "down":
                for_payment = f"Quote {payment_values["account_number"]}"
            else:
                for_payment = f"Account {payment_values["account_number"]}"
            
            if env.lower() in ["local", "dev"]:
                print(f"Email sent to Aglie with: New {payment_values["payment_type"]} Payment of {payment_values['total_amount']} has been made for {for_payment}")
            else:
                try:
                    email_content = f"New {payment_values["payment_type"]} Payment of {payment_values['total_amount']} has been made for {for_payment}"
                    email_queue = EmailQueue()
                    email_queue.send_message("accounting@agile-pf.com", "New Payment through PAVO Insure portal", email_content)
                except Exception as e:
                    print(f"Email Error: {e}")
        
        return {
            "success": is_success,
            "transaction_id": transaction_id,
            "message": message
        }
    
    async def push_invoice_receipt(self, data):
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

        print("Pushing Payment: ", body_data)
        print("Headers: ", headers)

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
        
        schedule_id = None
        is_success = False
        message=""
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])

        attribute_values = {
            "paymentType": payment_values["payment_type"],
            "AccountNumber": payment_values["account_number"],
            "postalCode": payment_values["postal_code"],
        }
        
        body_data = {
            "emailAddress": self.application["insured"]["contact"]["email"],
            "publicTokenId": payment_values["token"],
            "attributeValues": attribute_values
        }

        
        response = self.make_api_request("POST", "/autoPay", body_data, headers=headers)
        if response.status_code == 201:
            # Getting the schedule_id 
            is_success = True
            schedule_id = response.headers.get("Location").split('/')[-1]
            print("Schedule ID: ", schedule_id)
        else:
            message = response.json()["message"]

        return {
            "success": is_success,
            "schedule_id": schedule_id,
            "message": message
        }

    def create_token(self, payment, body_data = None):
        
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
        headers = self.get_headers(self.application["quotes"][0]["providerShortName"])
        
        response = self.make_api_request("GET", f"/tokens/{token}", headers=headers)
        if response.status_code != 200:
            raise GeneralException(status_code=response.status_code, detail="Something went wrong with the payment validation")
        
        return True

    async def get_transaction_fees(self, provider_short_name, amount, is_quote = True):
        headers = self.get_headers(provider_short_name)
        
        url = f"/transactionFees?amount={amount}"
        if provider_short_name == "capital":
            account_number = self.application["quotes"][0]["quoteNumber"]
            
            postal_code = self.application["insured"]["addresses"]["risk"]["zip"]
            url += f"&paymentType=down&accountNumber={account_number}&postalCode={postal_code}"

        response = self.make_api_request("GET", endpoint=url, headers=headers)
        return response.json()
    
    def get_headers(self, provider_short_name):
        headers = None
        
        if self.impersonationKey is None:
            key = "EPAY_" + provider_short_name.upper() + "_KEY"
            self.impersonationKey = os.environ.get(key)
            
        if not self.impersonationKey is None:
            headers = {
                "impersonationAccountKey": self.impersonationKey
            }
        
        return headers
    
    def calculate_months_payment_due(self, first_payment_due):
        today = datetime.today().date()
        effective_date = first_payment_due - relativedelta(months=1)
        
        # Calculate the difference
        delta = relativedelta(today, effective_date)
        months_passed = delta.years * 12 + delta.months
        
        return months_passed
    
    def calculate_months_payment_past_due(self, total_payments_due, monthly_payment, total_payments_made):
        total_amount_due = total_payments_due * monthly_payment
        total_amount_left = total_amount_due - (total_payments_made if total_payments_made else 0)
        total_number_of_payments_left = total_amount_left / monthly_payment
        
        return math.ceil(total_number_of_payments_left)
        
    def add_new_payment(self, payment_data):
        new_payment = ApplicationPayment(**payment_data)
        self.db.add(new_payment)
        self.db.commit()