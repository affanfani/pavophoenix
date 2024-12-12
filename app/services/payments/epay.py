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
        self.hack_application_uid = "app_2nw8sH4EMo6Cuh52gKvCEERd7VV"
        self.hack_endorsement_uid = "end_2p83AqPKb2Jor98zPpZ11qboVAy"
        self.hack_quote_number = 7500209
        self.hack_account_number = 6427822
        
    def make_payment(self, amount, fee, token_id, headers, application_account_number, application_quote_number):

        transaction_id = None
        schedule_id = None

        attribute_values = {
            "paymentType": "installment",
            "accountNumber": self.application["quotes"][0]["quoteNumber"],
            "postalCode": self.application["insured"]["addresses"]["risk"]["zip"],
        }
        
        # Checking payment type and according to that sending payments to epay            
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_payment":
            if self.payment.payment_type == "down_payment":
                attribute_values["paymentType"] = "down"
                if self.application["uid"] == self.hack_application_uid:
                    attribute_values["accountNumber"] = self.hack_quote_number
                else:
                    attribute_values["accountNumber"] = self.application["quotes"][0]["quoteNumber"]

            if self.payment.payment_type == "monthly_payment":
                attribute_values["paymentType"] = "installment"
                attribute_values["accountNumber"] = application_account_number if application_account_number else application_quote_number
            
            total_amount = amount + Decimal(fee)
        
            body_data = {
                "payer": self.application["insured"]["contact"]["name"],
                "amount": float(total_amount),
                "payerFee": fee,
                "emailAddress": self.application["insured"]["contact"]["email"],
                "tokenId": token_id,
                "sendReceipt": True,
                "attributeValues": attribute_values
            }

            if self.payment.notes:
                body_data["comments"] = self.payment.notes

            response = self.api.make_request("POST", "/transactions", body_data, headers=headers)
            transaction_id = response.headers["Location"].split("/")[-1]

        elif self.payment.payment_type == "recurring_scheduled":
            attribute_values["paymentType"] = "Installment"
            attribute_values["accountNumber"] = self.application["quotes"][0]["accountNumber"]
            
            body_data = {
                "emailAddress": self.application["insured"]["contact"]["email"],
                "publicTokenId": token_id,
                "attributeValues": attribute_values
            }
            response = self.api.make_request("POST", "/autoPay", body_data, headers=headers)
            schedule_id = response.headers.get("Location").split('/')[-1]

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

        token_id = response.headers["Location"].split("/")[-1]

        self.validate_token(token_id)
        
        return token_id
    
    def validate_token(self, token_id):
        headers = self.get_headers()
        
        response = self.api.make_request("GET", f"/tokens/{token_id}", headers=headers)
        return response

    async def get_transaction_fees(self, amount):

        headers = self.get_headers()
        
        url = f"/transactionFees?amount={amount}"
        if self.application["quotes"][0]["providerShortName"] == "capital":
            if self.application["uid"] == self.hack_application_uid:
                account_number = self.hack_quote_number
            else:
                account_number = self.application["quotes"][0]["quoteNumber"]
            
            postal_code = self.application["insured"]["addresses"]["risk"]["zip"]
            url += f"&paymentType=down&accountNumber={account_number}&postalCode={postal_code}"

        response = self.api.make_request("GET", endpoint=url, headers=headers)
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
    
    