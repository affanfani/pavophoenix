import os
from decimal import Decimal

from app.utils.exceptions import GeneralException
from app.utils.epay_api import EPayAPI


class EPayService:
    
    def __init__(self, application=None, payment=None):
        self.application = application
        self.payment = payment
        self.api = EPayAPI()
        self.impersonationKey = None
        
    def make_payment(self, amount, fee, token_id, headers):

        transaction_id = None
        schedule_id = None

        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_payment":
            total_amount = amount + Decimal(fee)
        
            body_data = {
                "payer": self.application["insured"]["contact"]["name"],
                "amount": float(total_amount),
                "payerFee": fee,
                "emailAddress": self.application["insured"]["contact"]["email"],
                "tokenId": token_id,
                "sendReceipt": True,
                "attributeValues": {
                    "quoteNumber": self.application["quotes"][0]["quoteNumber"]
                }
            }

            if self.payment.notes:
                body_data["comments"] = self.payment.notes

            response = self.api.make_request("POST", "/transactions", body_data, headers=headers)
            transaction_id = response.headers["Location"].split("/")[-1]

        elif self.payment.payment_type == "recurring_scheduled":
            body_data = {
                "emailAddress": self.application["insured"]["contact"]["email"],
                "publicTokenId": token_id,
                "attributeValues": {
                    "paymentType": "installment",
                    "accountNumber": self.application["quotes"][0]["accountNumber"],
                    "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
                }
            }
            response = self.api.make_request("POST", "/autoPay", body_data, headers=headers)
            schedule_id = response.headers.get("Location").split('/')[-1]

        if response.status_code != 201:
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"])

        return transaction_id, schedule_id

    def create_token(self):
        body_data = {
            "payer": self.application["insured"]["contact"]["name"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "attributeValues": {}
        }

        # According to payment type send body data attributeValues
        if self.payment.payment_type == "down_payment":
            body_data["attributeValues"]["QuoteNumber"] = self.application["quotes"][0]["quoteNumber"]
        elif self.payment.payment_type == "monthly_payment" and self.application['status'] == "pendingApproval":
            body_data["attributeValues"]["QuoteNumber"] = self.application["quotes"][0]["quoteNumber"]
        else:
            body_data["attributeValues"]["AccountNumber"] = self.application["quotes"][0]["accountNumber"]

        if self.payment.payment_method == "ACH":
            body_data["bankAccountInformation"] = {
                "accountHolder": self.payment.bank_account.account_holder,
                "accountNumber": self.payment.bank_account.account_number,
                "routingNumber": self.payment.bank_account.routing_number,
                "accountType": self.payment.bank_account.account_type
            }
        elif self.payment.payment_method == "CC":
            body_data["creditCardInformation"] = {
                "accountHolder": self.payment.credit_card.account_holder,
                "cardNumber": self.payment.credit_card.card_number,
                "cvc": self.payment.credit_card.cvc,
                "month": self.payment.credit_card.expiration_month,
                "year": self.payment.credit_card.expiration_year,
                "postalCode": self.payment.credit_card.zip_code
            }
        
        headers = self.get_headers()
        response = self.api.make_request("POST", "/tokens", body_data, headers)

        if response.status_code != 201:
            print(f"Token Error")
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"])

        token_id = response.headers["Location"].split("/")[-1]

        validation_response = self.validate_token(token_id)
        if validation_response.status_code != 200:
            raise GeneralException(status_code=validation_response.status_code, detail="Something went wrong with the payment validation")
        
        return token_id
    
    def validate_token(self, token_id):
        headers = self.get_headers()
        
        response = self.api.make_request("GET", f"/tokens/{token_id}", headers=headers)
        return response

    async def get_transaction_fees(self, amount):
        headers = self.get_headers()
        
        response = self.api.make_request("GET", f"/transactionFees?amount={amount}", headers=headers)
        return response.json()
    
    def get_headers(self):
        headers = None
        
        if self.impersonationKey is None:
            key = "EPAY_" + self.application["quotes"][0]["providerShortName"].upper() + "_KEY"
            self.impersonationKey = os.environ.get(key)
            
        if not self.impersonationKey is None:
            headers = {
                "impersonationAccountKey": self.impersonationKey
            }
        
        return headers
    
    