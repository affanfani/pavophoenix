from decimal import Decimal
import os

from app.models.application.application import Application
from app.models.application.application_payment import ApplicationPayment
from app.models.application.application_status import ApplicationStatus
from app.models.agency import Agency
from app.schemas.payment import PaymentRequestDTO

from app.services.application import ApplicationService

from app.utils.exceptions import GeneralException
from app.utils.slack import Slack
from app.utils.epay_api import EPayAPI

from sqlalchemy import text
from sqlalchemy.orm import Session
from datetime import datetime
from dateutil.relativedelta import relativedelta


class PaymentService:
    
    def __init__(self, db: Session, application_uid = None):
        self.db = db
        self.application_uid = application_uid
        self.application = None
        self.headers = None
        self.payment = None
        self.api = EPayAPI()
        self.impersonationKey = None

    async def get_payment_information(self):
        
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.application_uid, with_id=True)
        
        if self.application:
            agency = (
                self.db.query(Agency)
                .filter(
                    Agency.agency_uid == self.application["agencyUid"],
                )
                .first()
            )

            payment_history_response = self.get_payment_history()
            
            payment_history = payment_history_response["history"]
            monthly_payment_count = payment_history_response["monthly_payment_count"]
            monthly_payment_total = payment_history_response["monthly_payment_total"]
            down_payment_total = payment_history_response["down_payment_total"]

            agency_details = {
                "name": agency.contact.name,
                "email": agency.contact.email,
                "address1": agency.business_address.address1,
                "city": agency.business_address.city,
                "state": agency.business_address.state,
                "zip": agency.business_address.zip
            }

            financing_details = {
                "down_payment": self.application["quotes"][0]["quoteTerms"]["dueAtSigning"],
                "amount_financed": self.application["quotes"][0]["quoteTerms"]["amountFinanced"],
                "number_of_payments": self.application["quotes"][0]["quoteTerms"]["numberOfPayments"],
                "monthly_payment": self.application["quotes"][0]["quoteTerms"]["paymentAmount"],
                "pfa": self.application["quotes"][0]["agreements"]["unsigned"]["url"]
            }
            
            first_payment_due = datetime.strptime(self.application["quotes"][0]["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()
            down_payment = self.application["quotes"][0]["quoteTerms"]["dueAtSigning"]
            monthly_payment = self.application["quotes"][0]["quoteTerms"]["paymentAmount"]
            due_date = first_payment_due.strftime("%m/%d/%Y")
            number_of_payments = self.application["quotes"][0]["quoteTerms"]['numberOfPayments']
            amount = 0
            number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
            
            if down_payment - down_payment_total > 0:
                down_payment_due  = down_payment - down_payment_total

            total_monthly_dues = number_of_monthly_payments_due * monthly_payment
            total_monthly_paid = payment_history_response["monthly_payment_total"]
            monthly_due = total_monthly_dues - total_monthly_paid

            if self.application['status'] == "quoteAccepted" and monthly_due > 0:
                amount = down_payment_due + monthly_due

            elif self.application['status'] == "quoteAccepted":
                amount = down_payment_due
            elif self.application['status'] in ["activated", "latePayment", "intentToCancel"]:
                amount = monthly_due
            
            if monthly_payment_count < number_of_payments and monthly_payment_count != 0:
                due_date = first_payment_due + relativedelta(months=monthly_payment_count)
                due_date = due_date.strftime("%m/%d/%Y") 
            
            elif monthly_payment_count == number_of_payments:
                due_date = None

            fees = await self.get_transaction_fees(amount)

            total = {
                "cc": Decimal(amount) + Decimal(fees["creditCardPayerFee"]),
                "ach": Decimal(amount) + Decimal(fees["achPayerFee"])
            }

            payment_details = {
                "amount": amount,
                "fees": fees,
                "total": total,
                "number_of_monthly_payments_due": number_of_monthly_payments_due,
                "due_date": due_date,
                "autopay": True if payment_history_response and payment_history.all()[-1].payment_type == 'recurring_scheduled' else False
            }

            return {
                "application_uid": self.application["uid"],
                "policies": self.application['policies'],
                "status": self.application['status'],
                "insured": self.application["insured"],
                "provider": self.application["quotes"][0]["providerShortName"],
                "down_payment_completed": True if payment_history_response["history"] else False,
                "set_payments": False,
                "set_payments_completed": False,
                "financing_details": financing_details,
                "payment_details": payment_details,
                "payment_histories": payment_history.filter(ApplicationPayment.payment_type!="recurring_scheduled").all(),
                "agency": agency_details,
            }
        else:
            return None
    
    async def make_payment(self, payment: PaymentRequestDTO):
        
        self.payment = payment

        down_payment_made = 0
        monthly_payment_made = 0

        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.payment.application_uid, with_id=True)
        
        first_payment_due = datetime.strptime(self.application["quotes"][0]["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()
        number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)

        token_response = self.create_token()
        if token_response.status_code != 201:
            print(f"Token Error")
            raise GeneralException(status_code=token_response.status_code, detail=token_response.json()["message"])

        token_id = token_response.headers["Location"].split("/")[-1]
        
        validation_response = self.validate_token(token_id)
        if validation_response.status_code == 200:

            payment_history_response = self.get_payment_history()
            payment_history = payment_history_response["history"]
            monthly_payment_count = payment_history_response["monthly_payment_count"]
            monthly_payment_total = payment_history_response["monthly_payment_total"]
            down_payment_total = payment_history_response["down_payment_total"]

            if self.application["quotes"][0]["quoteTerms"]["dueAtSigning"] - down_payment_total > 0:
                down_payment_due  = self.application["quotes"][0]["quoteTerms"]["dueAtSigning"] - down_payment_total

            if down_payment_due > 0:
                down_payment_made = down_payment_due

            total_monthly_dues = number_of_monthly_payments_due * self.application["quotes"][0]["quoteTerms"]["paymentAmount"]
            total_monthly_paid = monthly_payment_total
            monthly_due = total_monthly_dues - total_monthly_paid

            if payment.payment_amount > down_payment_made:
                monthly_payment_made = payment.payment_amount - down_payment_made
            
            if payment.payment_amount:
                amount = payment.payment_amount
            else:
                if self.payment.payment_type == "down_payment":
                    if self.application['status'] == "quoteAccepted" and monthly_due > 0:
                        amount = down_payment_due + monthly_due
                        monthly_payment_made = monthly_due
                    else:
                        amount = down_payment_due
                else:
                    monthly_payment_made = monthly_due
            
            fees = await self.get_transaction_fees(amount)

            if payment.payment_method == "CC":
                fee = fees["creditCardPayerFee"]
            elif payment.payment_method == "ACH":
                fee = fees["achPayerFee"]

            headers = self.get_headers()
            schedule_id = None
            transaction_id = None
            
            # Checking payment type and according to that sending payments to epay            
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

                if payment.notes:
                    body_data["comments"] = payment.notes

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
                # Getting the schedule_id 
                schedule_id = response.headers.get("Location").split('/')[-1]
            
            payment_type = self.payment.payment_type.replace("_", " ").title()

            if response.status_code != 201:
                raise GeneralException(status_code=response.status_code, detail=response.json()["message"])
            
            slack_util = Slack()
            slack_message = f"{payment_type} received for Quote: {self.application["quotes"][0]["uid"]} ({self.application["insured"]["contact"]["name"]})"
            slack_util.send_message(slack_message, "#portal-accepted-quotes")
            
            
            payment_data = {
                "application_id": self.application["id"],
                "quote_uid": self.application["quotes"][0]["uid"],
                "token_id": token_id,
                "payment_type": self.payment.payment_type,
                "schedule_id": schedule_id,
                "transaction_id": transaction_id,
                "payment_method": payment.payment_method.lower(),
                "payment_amount": amount,
                "fees": fee
            }
            
            if down_payment_made > 0:
                payment_data["payment_type"] = "down_payment"
                payment_data["payment_amount"] = down_payment_made
                fees = await self.get_transaction_fees(down_payment_made)

                if payment.payment_method == "CC":
                    fee = fees["creditCardPayerFee"]
                elif payment.payment_method == "ACH":
                    fee = fees["achPayerFee"]
                
                payment_data["fees"] = fee
                new_payment = ApplicationPayment(**payment_data)
                self.db.add(new_payment)
                self.db.commit()
            
            if monthly_payment_made > 0:
                if monthly_payment_count > 0:
                    for payment in payment_history.all():
                        if payment.payment_type == "monthly_payment":
                            last_payment_made = payment.payment_amount
                            break

                    if last_payment_made < monthly_payment_made:          
                        payment_data["payment_type"] = "monthly_payment"
                        payment_data["payment_amount"] = monthly_payment_made - last_payment_made
                        fees = await self.get_transaction_fees(payment_data["payment_amount"])

                        if payment.payment_method == "CC":
                            fee = fees["creditCardPayerFee"]
                        elif payment.payment_method == "ACH":
                            fee = fees["achPayerFee"]
                        
                        payment_data["fees"] = fee
                        new_payment = ApplicationPayment(**payment_data)
                        self.db.add(new_payment)
                        self.db.commit()
                        monthly_payment_made -= last_payment_made

                while True:
                    if monthly_payment_made > 0:
                        if monthly_payment_made > self.application["quotes"][0]["quoteTerms"]["paymentAmount"]:
                            paid_amount = self.application["quotes"][0]["quoteTerms"]["paymentAmount"]
                        else:
                            paid_amount = monthly_payment_made
                        payment_data["payment_type"] = "monthly_payment"
                        payment_data["payment_amount"] = paid_amount
                        fees = await self.get_transaction_fees(paid_amount)

                        if payment.payment_method == "CC":
                            fee = fees["creditCardPayerFee"]
                        elif payment.payment_method == "ACH":
                            fee = fees["achPayerFee"]
                        
                        payment_data["fees"] = fee
                        new_payment = ApplicationPayment(**payment_data)
                        self.db.add(new_payment)
                        self.db.commit()
                        monthly_payment_made -= paid_amount
                    else:
                        break
            
            if self.payment.payment_type == "down_payment":
                application_service = ApplicationService(self.db)
                await application_service.update_status(self.application["id"], "pendingApproval")
            
            return True

        else:
            raise GeneralException(status_code=validation_response.status_code, detail="Something went wrong with the payment validation")

    def create_token(self):
        body_data = {
            "payer": self.application["insured"]["contact"]["name"],
            "emailAddress": self.application["insured"]["contact"]["email"],
            "attributeValues": {}
        }

        # According to payment type send body data attributeValues
        if self.payment.payment_type == "down_payment":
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
        
        return response
    
    def validate_token(self, token_id):
        headers = self.get_headers()
        
        response = self.api.make_request("GET", f"/tokens/{token_id}", headers=headers)
        return response

    async def get_transaction_fees(self, amount):
        print(f"Get transaction fees for Amount: {amount}")
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.application_uid, with_id=True)
        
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
    
    def calculate_months_payment_due(self, first_payment_due):
        today = datetime.today().date()
        effective_date = first_payment_due - relativedelta(months=1)
        
        # Calculate the difference
        delta = relativedelta(today, effective_date)
        months_passed = delta.years * 12 + delta.months
        
        return months_passed
        
    def get_payment_history(self):
        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
            )
            .order_by(ApplicationPayment.created_at.asc())
        )

        monthly_payment_count = (
            payment_history
            .filter(
                ApplicationPayment.payment_type != "down_payment", 
                ApplicationPayment.payment_type != "recurring_scheduled"
                )
            .count()
        )

        monthly_payment_total = (
            payment_history
            .filter(
                ApplicationPayment.payment_type != "down_payment", 
                ApplicationPayment.payment_type != "recurring_scheduled"
                )
            .with_entities(
                text("COALESCE(SUM(payment_amount), 0) AS total")
            )
            .first()
        )

        down_payment_total = (
            payment_history
            .filter(ApplicationPayment.payment_type == "down_payment")
            .with_entities(
                text("COALESCE(SUM(payment_amount), 0) AS total")
            )
            .first()
        )

        return {
            "history": None if not payment_history.all() else payment_history,
            "monthly_payment_count": 0 if not monthly_payment_count else monthly_payment_count,
            "monthly_payment_total": 0 if not monthly_payment_total else monthly_payment_total[0],
            "down_payment_total": 0 if not down_payment_total else down_payment_total[0]
        }