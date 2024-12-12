import os
import math
from datetime import datetime
from decimal import Decimal
from sqlalchemy import text
from sqlalchemy.orm import Session
from dateutil.relativedelta import relativedelta

from app.models.application.application_payment import ApplicationPayment
from app.models.agency import Agency

from app.schemas.payment import PaymentRequestDTO
from app.services.application import ApplicationService
from app.services.payments.epay import EPayService


from app.services.payments.oneinc import OneIncService

from app.services.quote import QuoteService
from app.utils.constants import Constants
from app.utils.slack import Slack

from app.models.application.application_payment import ApplicationPayment

class PaymentService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, application=None, payment_service=None):
        self.db = db
        self.application = application
        self.payment_service = payment_service
        self.hack_application_uid = "app_2nw8sH4EMo6Cuh52gKvCEERd7VV"
        self.hack_endorsement_uid = "end_2p83AqPKb2Jor98zPpZ11qboVAy"
        self.hack_quote_number = 7500209
        self.hack_account_number = 6427822
    
    @classmethod
    async def create(cls, db, application_uid):
        print(f"Creating Payment Service for Application UID: {application_uid}")
        if not application_uid:
            slack_message = "application_uid cannot be None when initializing PaymentService"
            await cls.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None

        application_service = ApplicationService(db)
        application = await application_service.get(application_uid, with_id=True)
        if not application:
            # Handle the case where the application is not found
            return None
        
        application_id = application["id"]
        print(f"Application ID: {application_id}")

        quote_service = QuoteService(db)
        quotes = quote_service.get_quotes_by_application_id(application_id)

        # Get the accepted quote
        accepted_quote = None
        for quote in quotes:
            if quote.status == "accepted":
                accepted_quote = quote
                break

        print(f"Accepted Quote: {accepted_quote}")

        # Initialize payment service if a provider UID exists
        payment_service = None
        if accepted_quote and accepted_quote.provider_uid:
            payment_service = cls.initialize_payment_service(accepted_quote.provider_uid, application)

        return cls(db, application, payment_service)
    
    @classmethod
    def initialize_payment_service(cls, provider_uid, application):
        
        # EPAY
        # ================================================
        if provider_uid == Constants.PROVIDER_STETSON \
        or provider_uid == Constants.PROVIDER_AGILE \
        or provider_uid == Constants.PROVIDER_CAPITAL:
            
            print(f"Application: {application}")
            return EPayService(application)
        
        # ONE Inc.
        # ================================================
        if provider_uid == Constants.PROVIDER_SIUPREM:
            return OneIncService(application)
    
    async def make_payment(self, payment: PaymentRequestDTO):

        if not self.application:
            return None
        
        self.payment = payment
        self.payment_service.payment = payment
        
        payment_history = (
                self.db.query(ApplicationPayment)
                .filter(
                    ApplicationPayment.application_id == self.application["id"],
                        )
                .order_by(ApplicationPayment.created_at.asc())  
        )

        endorsement_down_payment = payment_history.filter(
            ApplicationPayment.endorsement_uid.isnot(None),
            ApplicationPayment.application_id == self.application["id"],
            ApplicationPayment.payment_type == "down_payment"
        ).first()

        down_payment = Decimal(0.0)
        amount_financed = Decimal(0.0)
        monthly_payment = Decimal(0.0)
        application_quote_number = None
        application_account_number = None
        
        for quote in self.application["quotes"]:
            if "endorsementUid" in quote:
                if endorsement_down_payment:
                    down_payment += quote["quoteTerms"]["dueAtSigning"]
                    amount_financed += quote["quoteTerms"]["amountFinanced"]
                    monthly_payment += quote["quoteTerms"]["paymentAmount"]
            else:
                application_quote_number = quote["quoteNumber"]
                if "accountNumber" in quote:
                    application_account_number = quote["accountNumber"]
                down_payment += quote["quoteTerms"]["dueAtSigning"]
                amount_financed += quote["quoteTerms"]["amountFinanced"]
                monthly_payment += quote["quoteTerms"]["paymentAmount"]
        
        #down_payment = self.application["quotes"][0]["quoteTerms"]["dueAtSigning"]
        #monthly_payment = self.application["quotes"][0]["quoteTerms"]["paymentAmount"]

        # sum all payments with payment type down_payment
        total_down_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "down_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        down_payment_open = down_payment - (total_down_payment if total_down_payment else 0)
    
        # sum all payments with payment type monthly_payment
        total_monthly_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "monthly_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        
        if total_monthly_payment == 0 or total_monthly_payment is None:
            monthly_payment_count = 0
        else:
            monthly_payment_count = total_monthly_payment // monthly_payment
        
        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False
        first_payment_due = datetime.strptime(self.application["quotes"][0]["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()
        number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
        number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, monthly_payment, total_monthly_payment)
        
        total_monthly_payments_due = number_of_monthly_payments_due * monthly_payment
        total_monthly_payments_past_due = number_of_monthly_payments_past_due * monthly_payment
        
        custom_amount = self.payment.custom_amount
        
        token_id = self.payment_service.create_token()

        monthly_payment_past_due = total_monthly_payments_due - (total_monthly_payment if total_monthly_payment else 0)
        
        monthly_payment_open = total_monthly_payments_due - (total_monthly_payment if total_monthly_payment else 0)
        
        if monthly_payment_open < 0:
            monthly_payment_open = (monthly_payment_count * monthly_payment) + monthly_payment_past_due - monthly_payment 
        
        if custom_amount:
            amount = Decimal(custom_amount)
    
        elif self.payment.payment_type == "down_payment":
            if self.application['status'] == "quoteAccepted" and number_of_monthly_payments_past_due > 0:
                amount = down_payment_open + (monthly_payment * number_of_monthly_payments_past_due)
            else:
                amount = down_payment_open
                
        else:
            if self.payment.autopay:
                amount = monthly_payment
            elif total_monthly_payments_past_due > 0:
                if autopay and number_of_monthly_payments_past_due > 1:
                    amount = monthly_payment_past_due - monthly_payment
                else:
                    amount = monthly_payment_past_due
            elif total_monthly_payments_past_due < 0:   
                amount = (monthly_payment_count * monthly_payment + monthly_payment) - total_monthly_payment
            else:
                amount = monthly_payment
                
        fees = await self.payment_service.get_transaction_fees(amount)

        if payment.payment_method == "CC":
            fee = fees["creditCardPayerFee"]
        elif payment.payment_method == "ACH":
            fee = fees["achPayerFee"]

        #  headers logicc will also move to the child functions
        headers = self.payment_service.get_headers() 
        schedule_id = None
        transaction_id = None

        transaction_id, schedule_id = self.payment_service.make_payment(amount, fee, token_id, headers, application_account_number, application_quote_number)
        
        payment_type = self.payment.payment_type.replace("_", " ").title()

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

        if self.application["uid"] == self.hack_application_uid:
            payment_data["endorsement_uid"] = self.hack_endorsement_uid
        
        # In this scenario we will be taking Custom Payment
        if custom_amount:
            if custom_amount >= down_payment_open and self.application['status'] == "quoteAccepted":
                payment_data["payment_amount"] = down_payment_open
                self.add_new_payment(payment_data)
                
                custom_amount = Decimal(custom_amount) - down_payment_open
                
                # Calculating Monthly Payments paid
                monthly_payments = custom_amount // monthly_payment   
            
                remaining_amount = custom_amount - (int(monthly_payments) * monthly_payment)
                
                for _ in range(int(monthly_payments)):
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = monthly_payment
                    self.add_new_payment(payment_data)
                
                if remaining_amount > 0:
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = remaining_amount
                    self.add_new_payment(payment_data)
            elif (
                custom_amount >= monthly_payment_open and  
                self.application['status'] in ["pendingApproval", "activated", "latePayment", "intentToCancel"]
            ):  
                payment_data["payment_amount"] = monthly_payment_open
                if monthly_payment_open > 0:
                    self.add_new_payment(payment_data)
                
                custom_amount = Decimal(custom_amount) - monthly_payment_open
                
                monthly_payments = custom_amount // monthly_payment   
                
                remaining_amount = custom_amount - (int(monthly_payments) * monthly_payment) 

                for _ in range(int(monthly_payments)):
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = monthly_payment 
                    self.add_new_payment(payment_data)
                    
                if remaining_amount > 0:
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["payment_amount"] = remaining_amount
                    self.add_new_payment(payment_data)
            else:
                if self.application['status'] == "quoteAccepted":
                    payment_data["payment_type"] = "down_payment"
                else:
                    payment_data["payment_type"] = "monthly_payment"
                payment_data["payment_amount"] = custom_amount
                self.add_new_payment(payment_data)
    
        #elif self.application["uid"] == "app_2olDlICmuc4zL0nrMOnCpTGFRmu":
        #    payment_data["payment_amount"] = 5580.09
        #    payment_data["payment_type"] = "down_payment"
        #    self.add_new_payment(payment_data)
        # In this scenario we will be taking Down Payment + monthly     
        elif self.application['status'] == "quoteAccepted" and number_of_monthly_payments_past_due > 0:
            # Creating Payment history for down Payment 
            payment_data["payment_amount"] = down_payment_open
            self.add_new_payment(payment_data)
            
            # Creating Payment history for the Monthly Installment
            payment_data["payment_amount"] = monthly_payment
            payment_data["payment_type"] = "monthly_payment"
            
            for _ in range(number_of_monthly_payments_past_due):
                self.add_new_payment(payment_data)
        else:
            if self.payment.payment_type == "down_payment":
                payment_data["payment_amount"] = down_payment_open
                payment_data["payment_type"] = "down_payment"
                self.add_new_payment(payment_data)

            elif self.payment.payment_type == "monthly_payment" and number_of_monthly_payments_past_due > 0:
                # Check if first Monthly installment should be for the full amount
                if number_of_monthly_payments_past_due > 1:
                    if not amount == number_of_monthly_payments_past_due * monthly_payment:
                        left_over_amount = amount - ((number_of_monthly_payments_past_due - 1) * monthly_payment)

                        # This check will only work for autopay payments
                        if autopay and left_over_amount <= 0:
                           left_over_amount = monthly_payment + left_over_amount
                           number_of_monthly_payments_past_due = number_of_monthly_payments_past_due - 1
        
                        payment_data["payment_amount"] = left_over_amount
                        self.add_new_payment(payment_data)
                    else:
                        payment_data["payment_amount"] = monthly_payment
                        self.add_new_payment(payment_data)
                else:
                    if not amount == monthly_payment:
                        payment_data["payment_amount"] = amount
                        self.add_new_payment(payment_data)
                
                # Creating Payment history for the Monthly Installment
                payment_data["payment_amount"] = monthly_payment
                payment_data["payment_type"] = "monthly_payment"
                
                for _ in range(number_of_monthly_payments_past_due - 1):
                    self.add_new_payment(payment_data)
            else:
                self.add_new_payment(payment_data)

        if self.payment.payment_type == "down_payment":
            # get the sum of all application payments where type is down_payemnt
            total_down_payment = (
                self.db.query(ApplicationPayment)
                .filter(
                    ApplicationPayment.application_id == self.application["id"],
                    ApplicationPayment.payment_type == "down_payment"
                )
                .with_entities(text("SUM(payment_amount)"))
                .scalar()
            )
            if total_down_payment == self.application["quotes"][0]["quoteTerms"]["dueAtSigning"] and self.application["status"] == "quoteAccepted":
                application_service = ApplicationService(self.db)
                await application_service.update_status(self.application["id"], "pendingApproval")
        
        return True
        
    async def get_payment_information(self, custom_amount):
        if not self.application:
            return None 

        agency = (
            self.db.query(Agency)
            .filter(
                Agency.agency_uid == self.application["agencyUid"],
            )
            .first()
        )

        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                    )
            .order_by(ApplicationPayment.created_at.asc())
            
        )

        endorsement_down_payment = payment_history.filter(
            ApplicationPayment.endorsement_uid.isnot(None),
            ApplicationPayment.application_id == self.application["id"],
            ApplicationPayment.payment_type == "down_payment"
        ).first()

        agency_details = {
            "name": agency.name,
            "email": agency.contact.email,
            "address1": agency.business_address.address1,
            "city": agency.business_address.city,
            "state": agency.business_address.state,
            "zip": agency.business_address.zip
        }

        down_payment = Decimal(0.0)
        amount_financed = Decimal(0.0)
        monthly_payment = Decimal(0.0)
        number_of_payments = 0
        pfa = None
        
        for quote in self.application["quotes"]:
            if "endorsementUid" in quote:
                if endorsement_down_payment:
                    down_payment += quote["quoteTerms"]["dueAtSigning"]
                    amount_financed += quote["quoteTerms"]["amountFinanced"]
                    monthly_payment += quote["quoteTerms"]["paymentAmount"]
            else:
                down_payment += quote["quoteTerms"]["dueAtSigning"]
                amount_financed += quote["quoteTerms"]["amountFinanced"]
                monthly_payment += quote["quoteTerms"]["paymentAmount"]
                pfa = quote["agreements"]["unsigned"]["url"]
                number_of_payments = quote["quoteTerms"]["numberOfPayments"]

        financing_details = {
            "down_payment": down_payment,
            "amount_financed": amount_financed,
            "number_of_payments": number_of_payments,
            "monthly_payment": monthly_payment,
            "pfa": pfa
        }

        #down_payment = self.application["quotes"][0]["quoteTerms"]["dueAtSigning"]
        #monthly_payment = self.application["quotes"][0]["quoteTerms"]["paymentAmount"]

        # sum all payments with payment type down_payment
        total_down_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "down_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        down_payment_open = down_payment - (total_down_payment if total_down_payment else 0)
        
        # sum all payments with payment type monthly_payment
        total_monthly_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "monthly_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )

        if total_monthly_payment == 0 or total_monthly_payment is None:
            monthly_payment_count = 0
        else:
            monthly_payment_count = total_monthly_payment // monthly_payment
        
        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False
        first_payment_due = datetime.strptime(self.application["quotes"][0]["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()
        due_date = first_payment_due.strftime("%m/%d/%Y")
        number_of_payments = self.application["quotes"][0]["quoteTerms"]['numberOfPayments']
        amount = 0
        number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
        number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, monthly_payment, total_monthly_payment)
        total_monthly_payments_due = number_of_monthly_payments_due * monthly_payment
        total_monthly_payments_past_due = number_of_monthly_payments_past_due * monthly_payment
        monthly_payment_past_due = total_monthly_payments_due - (total_monthly_payment if total_monthly_payment else 0)
    
     
        if self.application['status'] == "quoteAccepted" and number_of_monthly_payments_due > 0:
            amount = down_payment_open + (monthly_payment * number_of_monthly_payments_due)

        elif self.application['status'] == "quoteAccepted":
            amount = down_payment_open + monthly_payment_past_due
        elif self.application['status'] in ["activated", "latePayment", "intentToCancel"]:
            if total_monthly_payments_past_due > 0:
                if autopay and number_of_monthly_payments_past_due > 1:
                    amount = monthly_payment_past_due - monthly_payment
                else:
                    amount = monthly_payment_past_due
            elif total_monthly_payments_past_due < 0:
                amount = (monthly_payment_count * monthly_payment + monthly_payment) - total_monthly_payment
            else:
                amount = monthly_payment
        elif self.application['status'] == "pendingApproval" and number_of_monthly_payments_past_due > 0:
            amount = monthly_payment_past_due

        if custom_amount > 0:
            amount = custom_amount
        
        if monthly_payment_count < number_of_payments and monthly_payment_count != 0:
            due_date = first_payment_due + relativedelta(months=monthly_payment_count)
            due_date = due_date.strftime("%m/%d/%Y") 
        
        elif monthly_payment_count == number_of_payments:
            due_date = None

        if down_payment_open > 0:
            amount = down_payment_open
        
        fees = await self.payment_service.get_transaction_fees(amount)
        monthly_payment_fees = await self.payment_service.get_transaction_fees(monthly_payment)

        total = {
            "cc": Decimal(amount) + Decimal(fees["creditCardPayerFee"]),
            "ach": Decimal(amount) + Decimal(fees["achPayerFee"])
        }
        total_monthly_payment = {
            "cc": Decimal(monthly_payment) + Decimal(monthly_payment_fees["creditCardPayerFee"]),
            "ach": Decimal(monthly_payment) + Decimal(monthly_payment_fees["achPayerFee"])
        }

        payment_details = {
            "amount": amount,
            "fees": fees,
            "total": total,
            "monthly_amount":monthly_payment,
            "monthly_payment_fees": monthly_payment_fees, 
            "total_monthly_payment": total_monthly_payment,
            "number_of_monthly_payments_due": number_of_monthly_payments_due,
            "number_of_monthly_payments_past_due": number_of_monthly_payments_past_due,
            "due_date": due_date,
            "autopay": autopay
        }

        if self.application["uid"] == self.hack_application_uid:
            payment_details["end_down_payment_completed"] = True if endorsement_down_payment else False,
            payment_details["autopay"] = False

        return {
            "application_uid": self.application["uid"],
            "policies": self.application['policies'],
            "status": self.application['status'],
            "insured": self.application["insured"],
            "provider": self.application["quotes"][0]["providerShortName"],
            "down_payment_completed": True if down_payment_open == 0 else False,
            "set_payments": False,
            "set_payments_completed": False,
            "financing_details": financing_details,
            "payment_details": payment_details,
            "payment_histories": payment_history.filter(
                ApplicationPayment.payment_type!="recurring_scheduled"
                                                        ).all(),
            "agency": agency_details,
            "custom_amount": self.application["customAmount"]
        }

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
