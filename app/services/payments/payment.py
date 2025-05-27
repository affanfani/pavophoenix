from decimal import Decimal
import json
import os
import math
from fastapi import Request
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_, text

from sqlalchemy.orm import Session, joinedload
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
from email.utils import parseaddr

from app.models.application.application import Application
from app.models.application.application_payment import ApplicationPayment
from app.models.agency import Agency

from app.models.application.application_payment_fees import ApplicationPaymentFees
from app.models.application.quote import Quote
from app.models.insured import Insured
from app.schemas.payment import PaymentRequestDTO

from app.services.application import ApplicationService
from app.services.payments.epay import EPayService
from app.services.payments.oneinc import OneIncService
from app.services.payments.first_link import FirstLinkPaymentService
from app.services.providers.provider import ProviderService
from app.services.quote import QuoteService

from app.utils.email import EmailQueue
from app.utils.exceptions import GeneralException
from app.utils.constants import Constants
from app.utils.slack import Slack

from app.templates.payment_notification import email_body

# Constants for Streetsmart Agency
STREETSMART_DOMAIN = 'streetsmart.insurance'
STREETSMART_AGENCY_HELLO_EMAIL = 'hello@streetsmart.insurance'

class PaymentService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, application=None, accepted_quote=None, payment_service=None, provider_uid=None):
        self.db = db
        self.application = application
        self.accepted_quote = accepted_quote
        self.payment_service = payment_service
        self.provider_uid = provider_uid
    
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
            payment_service_instance = cls(db, application, accepted_quote)
            payment_service = payment_service_instance.initialize_payment_service(application, accepted_quote.provider_uid)

        return cls(db, application, accepted_quote, payment_service, accepted_quote.provider_uid)

    def initialize_payment_service(self, application, provider_uid):
        
        self.provider_uid = provider_uid
        
        # EPAY
        # ================================================
        if provider_uid == Constants.PROVIDER_STETSON \
        or provider_uid == Constants.PROVIDER_AGILE \
        or provider_uid == Constants.PROVIDER_CAPITAL:
            
            print(f"Application: {application}")
            return EPayService(self.db, application)
        
        # ONE Inc.
        # ================================================
        if provider_uid == Constants.PROVIDER_SIUPREM:
            return OneIncService(self.db, application)
        
        # First Link.
        # ================================================
        if provider_uid == Constants.PROVIDER_FIRSTLINK:
            return FirstLinkPaymentService(self.db, application)
    
    async def get_payment_information(self, custom_amount):

        print("Getting Payment Information: ", custom_amount)
        
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.application["uid"], with_id=True)
        
        if not self.application:
            return None 

        agency = (
            self.db.query(Agency)
            .filter(
                Agency.agency_uid == self.application["agencyUid"],
            )
            .first()
        )

        #calculated_data = await self.calculate_payment_info(custom_amount=custom_amount)
        #self.calculated_data = calculated_data

        payment_information = await self.application_payment_information()

        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                ApplicationPayment.deleted_at.is_(None)
                    )
            .order_by(ApplicationPayment.created_at.desc())
            
        )
        
        agency_details = {
            "uid": agency.agency_uid,
            "name": agency.name,
            "email": agency.contact.email,
            "address1": agency.business_address.address1,
            "city": agency.business_address.city,
            "state": agency.business_address.state,
            "zip": agency.business_address.zip
        }

        return {
            "application_uid": self.application["uid"],
            "policies": self.application['policies'],
            "status": self.application['status'],
            "insured": self.application["insured"],
            "provider": self.application["quotes"][0]["providerShortName"],
            "provider_name": self.application["quotes"][0]["providerName"],
            "set_payments": False,
            "set_payments_completed": False,
            "payment_details": payment_information,
            "payment_histories": payment_history.filter(
                ApplicationPayment.payment_type!="recurring_scheduled").all(),
            "agency": agency_details,
            "custom_amount": self.application["customAmount"]
        }
    
    async def get_payment_history(self):
        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                ApplicationPayment.deleted_at.is_(None),
                ApplicationPayment.payment_type!="recurring_scheduled"
            )
            .order_by(ApplicationPayment.created_at.desc()).all()
        )

        return payment_history
    
    async def make_payment(self, payment: PaymentRequestDTO, request: Request):
        
        print("Making Payment: ", payment)
        
        if not payment:
            slack_message = f"Make Payment for provider {self.accepted_quote.provider_uid}: No payment DTO passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        self.payment = payment
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.payment.application_uid, with_id=True)

        paid_amount = self.payment.paid_amount if self.payment.paid_amount else 0
        if paid_amount <= 0:
            raise GeneralException(status_code=400, detail='Paid amount should be greater than 0')
        
        payment_info = await self.application_payment_information()
        print("Payment Info: ", payment_info)

        fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], paid_amount)
        fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
        
        total_amount = float(paid_amount) + float(fee)
        
        schedule_id = None
        transaction_id = None

        if payment.first_cc:
            if not payment.transaction_id:
                raise GeneralException(status_code=500, detail='transaction_id should be provided for FirstLink Onetime CC payment')
        
        user_ip = request.headers.get("X-User-IP")
        
        payment_values = {
            "payment_type": "installment",
            "payment_method": payment.payment_method,
            "account_number": None,
            "postal_code": self.application["insured"]["addresses"]["risk"]["zip"],
            "amount": float(paid_amount),
            "payer_fee": float(fee),
            "total_amount": float(total_amount),
            "payer": self.application["insured"]["contact"]["name"],
            "email_address": self.application["insured"]["contact"]["email"],
            "ip_address": user_ip
        }
        
        payment_data = {
            "application_id": self.application["id"],
            "endorsement_uid": None,
            "quote_uid": payment_info["quote_uid"],
            "payment_type": self.payment.payment_type,
            "payment_status": "Created",
            "payment_status_date": datetime.now(),
            "schedule_id": schedule_id,
            "transaction_id": transaction_id,
            "payment_method": payment.payment_method.lower(),
            "payment_amount": paid_amount,
            "fees": fee,
            "paid_by": payment.paid_by
        }
        
        # Checking payment type and according to that sending payments to epay            
        print("Payment Type: ", self.payment.payment_type)
        print("Payment Service: ", self.payment_service)
        if self.payment.payment_type != "recurring_scheduled":
            if payment.notes:
                payment_values["comments"] = payment.notes
            
            if self.payment.payment_type == "down_payment" or self.payment.payment_type == "down_payment_plus" or self.payment.payment_type == "endorsement_down_payment":
                # get quote_id from payment_info["quotes"] where quote_uid == payment_info["quote_uid"]
                for quotes in payment_info["quotes"]:
                    if quotes["quote_uid"] == self.payment.quote_uid:
                        quote_id = quotes["quote_id"]
                        is_endorsement = quotes["is_endorsement"]
                        endorsment_uid = quotes["endorsement_uid"]
                        down_payment_amount = quotes["down_payment_amount_due"]
                        monthly_payment_amount = quotes["monthly_payment_amount"]
                        break
                
                payment_data["endorsement_uid"] = endorsment_uid

                payment_values["payment_type"] = "down"
                payment_values["account_number"] = quote_id
            else:
                payment_values["account_number"] = payment_info["account_number"]

            if payment.first_cc:
                transaction_id = payment.transaction_id
                token_res = None
            else:
                payment_response = await self.push_payment(payment_values)

                if not payment_response["success"]:
                    return payment_response
                
                transaction_id = payment_response["transaction_id"]
                token_res = payment_response["token"]

            if self.payment.payment_type == "down_payment_plus":
                # save down payment payment
                payment_data["token_id"] = token_res
                payment_data["transaction_id"] = transaction_id
                payment_data["payment_type"] = "down_payment"
                payment_data["payment_amount"] = down_payment_amount

                self.add_new_payment(payment_data)

                # save monthly payment
                payment_data["payment_type"] = "monthly_payment"
                payment_data["payment_amount"] = monthly_payment_amount
                self.add_new_payment(payment_data)
            else:
                if self.payment.payment_type == "endorsement_down_payment":
                    payment_data["payment_type"] = "down_payment"
                
                payment_data["token_id"] = token_res
                payment_data["transaction_id"] = transaction_id
                self.add_new_payment(payment_data)

        
        elif self.payment.payment_type == "recurring_scheduled":
            payment_values["payment_type"] = "installment"
            payment_values["account_number"] = payment_info["account_number"]

            if payment.first_cc_recurring:
                schedule_id = self.payment_service.setup_autopay(payment_values)
            else:
                token_response = self.payment_service.create_token(self.payment, payment_values)
                if not token_response["success"]:
                    return {
                        "success": False,
                        "message": token_response["message"]
                    }
                token = token_response["token"]
                self.payment_service.validate_token(token)

                payment_values["token"] = token
                
                autopay_response = await self.payment_service.setup_autopay(payment_values)

                payment_data["token_id"] = token
                payment_data["payment_type"] = "recurring_scheduled"
                payment_data["schedule_id"] = schedule_id
                payment_data["payment_amount"] = 0
                payment_data["fees"] = 0
                self.add_new_payment(payment_data)

                if not autopay_response["success"]:
                    return autopay_response
                
                schedule_id = autopay_response["schedule_id"]
        
        payment_type = self.payment.payment_type.replace("_", " ").title()

        # Send Slack Message for received payment
        slack_util = Slack()
        slack_message = f"{payment_type} received for Quote: {self.application["quotes"][0]["uid"]} ({self.application["insured"]["contact"]["name"]})"
        slack_util.send_message(slack_message, "#portal-accepted-quotes")     
        
        # Email Details.
        broker_email = self.application['brokerEmail']
        _, email_addr = parseaddr(broker_email)
        domain = email_addr.split('@')[1] if '@' in email_addr else ''
        if domain.lower() == STREETSMART_DOMAIN:
            broker_email = STREETSMART_AGENCY_HELLO_EMAIL
        email_subject = f"Payment Received for Application Id : {self.application['id']}"
        email_body = {**payment_values, **payment_data}

        sender_details = {
            "to": broker_email,
            "subject": email_subject,
            "body": email_body
        }

        await self.send_payment_details(sender_details, payment.mails_flag, payment.unsubscribe_link)
        
        
        return {
            "success": True,
            "message": "Payment Processed Successfully"
        }
            
        if True:
            if self.payment.payment_type == "total_payment" or self.payment.payment_type == "custom_payment":
                # check if there is a down payment open
                break_loop = False
                print("Paid Amount: ", paid_amount)
                for quote_info in payment_info["quotes"]:
                    print("Quote Info Down Payment Open: ", quote_info["downPaymentOpen"])
                    payment_data["endorsement_uid"] = quote_info["endorsementUid"]
                    if quote_info["downPaymentOpen"] > 0:
                        payment_values["account_number"] = quote_info["quoteNumber"]
                        payment_data["quote_uid"] = quote_info["quoteUid"]
                        if quote_info["downPaymentOpen"] >= paid_amount:
                            amount_used = paid_amount
                            break_loop = True
                        else:
                            amount_used = quote_info["downPaymentOpen"]
                            
                        fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount_used, is_quote=True)
                        fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                        new_total_amount = float(amount_used) + fee
                        payment_values["total_amount"] = float(new_total_amount)
                        payment_values["payer_fee"] = fee
                        
                        paid_amount -= float(amount_used)

                        if payment.first_cc:
                            transaction_id = payment.transaction_id
                            token_res = None
                        else:
                            payment_response = await self.push_payment(payment_values)

                            if not payment_response["success"]:
                                return payment_response
                            
                            transaction_id = payment_response["transaction_id"]
                            token_res = payment_response["token"]
                        
                        payment_data["token_id"] = token_res
                        payment_data["payment_type"] = "down_payment"
                        payment_data["transaction_id"] = transaction_id
                        payment_data["payment_amount"] = amount_used
                        payment_data["fees"] = fee
                        self.add_new_payment(payment_data)

                        print("Make Total Payment - Provider UID: ", self.provider_uid)
                        print("Make Total Payment - Constants.PROVIDER_FIRSTLINK: ", Constants.PROVIDER_FIRSTLINK)
                        if self.provider_uid == Constants.PROVIDER_FIRSTLINK:
                            # process quote
                            await self.payment_service.process_quote(quote_info["quoteNumber"], amount_used)

                    if break_loop:
                        break

                print("Paid Amount: ", paid_amount)

                # if there is still an amount to pay, then it is a payment towards the monthly payments
                if paid_amount > 0:
                    payment_values["payment_type"] = "installment"
                    payment_values["account_number"] = calculated_data["application_account_number"]

                    fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], paid_amount, is_quote=False)
                    fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])

                    payment_values["total_amount"] = float(paid_amount) + fee
                    payment_values["payerFee"] = fee

                    if payment.first_cc:
                        transaction_id = payment.transaction_id
                        token_res = None
                    else:
                        payment_response = await self.push_payment(payment_values)

                        if not payment_response["success"]:
                            return payment_response
                        
                        transaction_id = payment_response["transaction_id"]
                        token_res = payment_response["token"]
                        
                    payment_data["token_id"] = token_res
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["transaction_id"] = transaction_id
                    payment_data["payment_amount"] = paid_amount
                    payment_data["fees"] = fee
                    self.add_new_payment(payment_data)

            
            elif self.payment.payment_type == "down_payment":
                payment_values["payment_type"] = "down"

                paid_amount = amount
                break_loop = False
                for quote_info in calculated_data["quotes_info"]:
                    payment_data["endorsement_uid"] = quote_info["endorsementUid"]
                    if quote_info["downPaymentOpen"] > 0:
                        if quote_info["accountNumber"]: 
                                print(f"Check Quote info: {quote_info['accountNumber']}") 
                                payment_values["account_number"] = quote_info["accountNumber"]  
                        else:  
                            payment_values["account_number"] = quote_info["quoteNumber"]
                            
                        payment_data["quote_uid"] = quote_info["quoteUid"]
                        if quote_info["downPaymentOpen"] >= paid_amount:
                            amount_used = paid_amount
                            break_loop = True
                        else:
                            amount_used = quote_info["downPaymentOpen"]
                            
                        fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount_used, is_quote=True)
                        fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                        new_total_amount = float(amount_used) + fee
                        payment_values["total_amount"] = float(new_total_amount)
                        payment_values["payerFee"] = fee
                        
                        paid_amount -= float(amount_used)

                        if payment.first_cc:
                            transaction_id = payment.transaction_id
                            token_res = None
                        else:
                            payment_response = await self.push_payment(payment_values)

                            if not payment_response["success"]:
                                return payment_response
                            
                            transaction_id = payment_response["transaction_id"]
                            token_res = payment_response["token"]
                        
                        payment_data["token_id"] = token_res
                        payment_data["payment_type"] = "down_payment"
                        payment_data["transaction_id"] = transaction_id
                        payment_data["payment_amount"] = amount_used
                        payment_data["fees"] = fee
                        self.add_new_payment(payment_data)

                        print("Make DP Payment - Provider UID: ", self.provider_uid)
                        print("Make DP Payment - Constants.PROVIDER_FIRSTLINK: ", Constants.PROVIDER_FIRSTLINK)
                        if self.provider_uid == Constants.PROVIDER_FIRSTLINK:
                            # process quote
                            await self.payment_service.process_quote(quote_info["quoteNumber"], amount_used)

                    if break_loop:
                        break
            
            elif self.payment.payment_type == "monthly_payment" or self.payment.payment_type == "late_payment":
                payment_values["payment_type"] = "installment"
                payment_values["account_number"] = calculated_data["application_account_number"]

                if payment.first_cc:
                    transaction_id = payment.transaction_id
                    token_res = None
                else:
                    payment_response = await self.push_payment(payment_values)

                    if not payment_response["success"]:
                        return payment_response
                    
                    transaction_id = payment_response["transaction_id"]
                    token_res = payment_response["token"]
                payment_data["token_id"] = token_res
                payment_data["payment_type"] = "monthly_payment"
                payment_data["transaction_id"] = transaction_id
                self.add_new_payment(payment_data)

                if self.payment.payment_type == "late_payment":
                    # if there are late fees, set them to paid
                    payment_fees = self.db.query(ApplicationPaymentFees).filter(
                        ApplicationPaymentFees.application_id == self.application["id"],
                        ApplicationPaymentFees.paid == 0,
                        ApplicationPaymentFees.deleted_at.is_(None)
                    ).options(
                        joinedload(ApplicationPaymentFees.fee)
                    ).all()

                    print("Payment Fees: ", payment_fees)
                    if payment_fees:
                        for payment_fee in payment_fees:
                            print("Payment Fee: ", payment_fee)
                            print("Payment Fee Fee Type: ", payment_fee.fee.fee_type_id)
                            if payment_fee.fee.fee_type_id == Constants.FEETYPE_LATE:
                                payment_fee.paid = 1
                                self.db.commit()

            elif self.payment.payment_type == "monthly_down_payment":
                # get monthly amount from amounts_due where type is monthly_payment
                monthly_payment_paid = next((d["amount"] for d in calculated_data["amounts_due"] if d["type"] == "monthly_payment"), None)
                monthly_payment_fees = next((d["fees"] for d in calculated_data["amounts_due"] if d["type"] == "monthly_payment"), None)
                down_payment_paid = next((d["amount"] for d in calculated_data["amounts_due"] if d["type"] == "down_payment"), None)
                down_payment_fees = next((d["fees"] for d in calculated_data["amounts_due"] if d["type"] == "down_payment"), None)
                
                paid_amount = down_payment_paid
                break_loop = False
                for quote_info in calculated_data["quotes_info"]:
                    if quote_info["downPaymentOpen"] > 0:
                        if self.provider_uid == Constants.PROVIDER_FIRSTLINK:
                            print("Make Monthly DP Payment - FIRSTLink")
                            down_fee = float(down_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            month_fee = float(monthly_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            fee = down_fee + month_fee

                            paid_amount = float(down_payment_paid) + float(monthly_payment_paid)

                            payment_values["account_number"] = quote_info["quoteNumber"]
                            payment_values["payerFee"] = round(fee, 2)
                            payment_values["total_amount"] = round(float(paid_amount) + float(fee), 2)

                            print("Make Monthly DP Payment - FIRSTLink - Payment Values: ", payment_values)

                        else:
                            if quote_info["downPaymentOpen"] >= paid_amount:
                                fee = float(down_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                                
                                payment_values["account_number"] = quote_info["quoteNumber"]
                                payment_values["payerFee"] = fee
                                payment_values["total_amount"] = float(quote_info["downPaymentOpen"]) + fee

                                payment_data["quote_uid"] = quote_info["quoteUid"]
                                payment_data["fees"] = fee
                                payment_data["payment_amount"] = quote_info["downPaymentOpen"]
                                
                                break_loop = True
                            else:
                                fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], quote_info["downPaymentOpen"], is_quote=True)
                                new_total_amount = float(quote_info["downPaymentOpen"]) + float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                                payment_values["total_amount"] = float(new_total_amount)
                                payment_values["payerFee"] = fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"]
                                paid_amount -= float(quote_info["downPaymentOpen"])
                            
                        if payment.first_cc:
                            transaction_id = payment.transaction_id
                            token_res = None
                        else:
                            payment_response = await self.push_payment(payment_values)

                            if not payment_response["success"]:
                                return payment_response
                            
                            transaction_id = payment_response["transaction_id"]
                            token_res = payment_response["token"]
                        
                        
                        if self.provider_uid == Constants.PROVIDER_FIRSTLINK:
                            payment_data["quote_uid"] = quote_info["quoteUid"]
                            payment_data["fees"] = float(down_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            payment_data["payment_amount"] = float(down_payment_paid)
                            payment_data["token_id"] = token_res
                            payment_data["payment_type"] = "down_payment"
                            payment_data["transaction_id"] = transaction_id
                            self.add_new_payment(payment_data)

                            payment_data["quote_uid"] = quote_info["quoteUid"]
                            payment_data["fees"] = float(monthly_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                            payment_data["payment_amount"] = float(monthly_payment_paid)
                            payment_data["token_id"] = token_res
                            payment_data["payment_type"] = "monthly_payment"
                            payment_data["transaction_id"] = transaction_id
                            self.add_new_payment(payment_data)
                        else:
                            payment_data["token_id"] = token_res
                            payment_data["payment_type"] = "down_payment"
                            payment_data["transaction_id"] = transaction_id
                            self.add_new_payment(payment_data)

                    if break_loop:
                        break

                if self.provider_uid != Constants.PROVIDER_FIRSTLINK:
                    fee = float(monthly_payment_fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
                    
                    payment_values["payment_type"] = "installment"
                    payment_values["account_number"] = calculated_data["application_account_number"] if calculated_data["application_account_number"] else calculated_data["application_quote_number"]

                    payment_values["payer_fee"] = fee
                    payment_values["total_amount"] = float(monthly_payment_paid) + fee
                    if payment.first_cc:
                        transaction_id = payment.transaction_id
                        token_res = None
                    else:
                        payment_response = await self.push_payment(payment_values)

                        if not payment_response["success"]:
                            return payment_response
                        
                        transaction_id = payment_response["transaction_id"]
                        token_res = payment_response["token"]

                    payment_data["token_id"] = token_res
                    payment_data["payment_type"] = "monthly_payment"
                    payment_data["transaction_id"] = transaction_id
                    payment_data["payment_amount"] = monthly_payment_paid
                    payment_data["fees"] = fee
                    self.add_new_payment(payment_data)

        elif self.payment.payment_type == "recurring_scheduled":
            payment_values["payment_type"] = "installment"
            payment_values["account_number"] = calculated_data["application_account_number"]

            if payment.first_cc_recurring:
                schedule_id = self.payment_service.setup_autopay(payment_values)
            else:
                token_response = self.payment_service.create_token(self.payment, payment_values)
                if not token_response["success"]:
                    return {
                        "success": False,
                        "message": token_response["message"]
                    }
                token = token_response["token"]
                self.payment_service.validate_token(token)

                payment_values["token"] = token
                
                autopay_response = await self.payment_service.setup_autopay(payment_values)

                payment_data["token_id"] = token
                payment_data["payment_type"] = "recurring_scheduled"
                payment_data["schedule_id"] = schedule_id
                payment_data["payment_amount"] = 0
                payment_data["fees"] = 0
                self.add_new_payment(payment_data)

                if not autopay_response["success"]:
                    return autopay_response
                
                schedule_id = autopay_response["schedule_id"]
        
        payment_type = self.payment.payment_type.replace("_", " ").title()

        # Send Slack Message for received payment
        slack_util = Slack()
        slack_message = f"{payment_type} received for Quote: {self.application["quotes"][0]["uid"]} ({self.application["insured"]["contact"]["name"]})"
        slack_util.send_message(slack_message, "#portal-accepted-quotes")     
        
        if self.payment.payment_type == "down_payment" or self.payment.payment_type == "monthly_down_payment":
            # get the sum of all application payments where type is down_payemnt
            total_down_payment = (
                self.db.query(ApplicationPayment)
                .filter(
                    ApplicationPayment.application_id == self.application["id"],
                    ApplicationPayment.payment_type == "down_payment",
                    ApplicationPayment.deleted_at.is_(None)
                )
                .with_entities(text("SUM(payment_amount)"))
                .scalar()
            )
            if total_down_payment == self.application["quotes"][0]["quoteTerms"]["dueAtSigning"] and self.application["status"] == "quoteAccepted":
                application_service = ApplicationService(self.db)
                await application_service.update_status(self.application["id"], "pendingApproval")
        
        # Email Details.
        broker_email = self.application['brokerEmail']
        _, email_addr = parseaddr(broker_email)
        domain = email_addr.split('@')[1] if '@' in email_addr else ''
        if domain.lower() == STREETSMART_DOMAIN:
            broker_email = STREETSMART_AGENCY_HELLO_EMAIL
        email_subject = f"Payment Received for Application Id : {self.application['id']}"
        email_body = {**payment_values, **payment_data}

        sender_details = {
            "to": broker_email,
            "subject": email_subject,
            "body": email_body
        }

        print("Sender Details: ", sender_details)

        await self.send_payment_details(sender_details, payment.mails_flag, payment.unsubscribe_link)
        
        return {
            "success": True,
            "message": "Payment Processed Successfully"
        }
    
    def calculate_months_payment_due(self, first_payment_due):
        today = datetime.today().date()
        effective_date = first_payment_due - relativedelta(months=1) + relativedelta(days=1)

        # Calculate the difference
        delta = relativedelta(today, effective_date)
        months_passed = delta.years * 12 + delta.months

        return months_passed
    
    def calculate_months_payment_past_due(self, total_payments_due, monthly_payment, total_payments_made):
        total_amount_due = float(total_payments_due * monthly_payment)
        total_amount_left = total_amount_due - (float(total_payments_made) if total_payments_made else float(0.0))
        total_amount_left = total_amount_left if total_amount_left > 0 else float(0.0)
        total_number_of_payments_left = 0 if total_amount_left == 0 else total_amount_left / monthly_payment
        
        return math.ceil(total_number_of_payments_left)
        
    def add_new_payment(self, payment_data):
        new_payment = ApplicationPayment(**payment_data)
        print("New Payment: ", new_payment)
        self.db.add(new_payment)
        self.db.commit()

    async def calculate_payment_info(self, make_payment=False, custom_amount=None):
        
        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                ApplicationPayment.deleted_at.is_(None)
                    )
            .order_by(ApplicationPayment.created_at.desc())
            
        )

        application_quote_number = None
        application_account_number = None
        amounts_due = []

        total_monthly_payment = (
            payment_history
            .filter(
                ApplicationPayment.payment_type == "monthly_payment"
            )
            .with_entities(text("SUM(payment_amount)"))
            .scalar()
        )
        total_monthly_payments = total_monthly_payment if total_monthly_payment else 0

        # subtract all paid late fees from the total_monthly_payments
        paid_fees = self.get_late_fees(self.application["id"], paid=True)
        total_monthly_payments = float(total_monthly_payments) - float(paid_fees)

        total_amount_monthly_payments_past_due = 0
        next_due_date = ""

        financing_details = {}
        
        quotes_info = []
        for quote in self.application["quotes"]:
            print("QUOTE: ", quote)
            down_payment = float(0.0)
            amount_financed = float(0.0)
            monthly_payment = float(0.0)
            number_of_payments = 0
            pfa = None

            if "endorsementUid" in quote:
                down_payment = quote["quoteTerms"]["dueAtSigning"]
            else:
                down_payment = quote["quoteTerms"]["dueAtSigning"]
                
                application_quote_number = quote["quoteNumber"]
                if "accountNumber" in quote:
                    application_account_number = quote["accountNumber"]             

            amount_financed = quote["quoteTerms"]["amountFinanced"]
            monthly_payment = float(quote["quoteTerms"]["paymentAmount"])
            number_of_payments = quote["quoteTerms"]["numberOfPayments"]
            
            pfa = quote["agreements"]["unsigned"]["url"]

            if "endorsementUid" not in quote:
                financing_details = {
                    "down_payment": down_payment,
                    "amount_financed": amount_financed,
                    "monthly_payment": monthly_payment,
                    "number_of_payments": number_of_payments,
                    "pfa": pfa
                }

            first_payment_due = datetime.strptime(quote["quoteTerms"]["firstPaymentDue"], "%Y-%m-%d").date()

            # sum all payments with payment type down_payment
            total_down_payment = (
                payment_history
                .filter(
                    ApplicationPayment.payment_type == "down_payment",
                    ApplicationPayment.quote_uid == quote["uid"]
                )
                .with_entities(text("SUM(payment_amount)"))
                .scalar()
            )
            total_down_payments = total_down_payment if total_down_payment else 0
            
            down_payment_taken = False
            for policy in self.application["policies"]:
                if policy["intermediaries"][0]["uid"] == os.environ.get('DIESEL_INT_UID'):
                    down_payment_taken = True
            
            if down_payment_taken:
                down_payment_open = 0
                total_amount_dp_due = 0
            else:
                down_payment_open = down_payment - (total_down_payment if total_down_payment else 0)
                total_amount_dp_due = quote["quoteTerms"]["dueAtSigning"] - total_down_payments

            if total_amount_dp_due > 0:
                if not any(d["type"] == "down_payment" for d in amounts_due):
                    amounts_due.append({
                        "due_date": "due_now",
                        "type": "down_payment",
                        "amount": total_amount_dp_due,
                    })
                else:
                    for item in amounts_due:
                        if item["type"] == "down_payment":
                            item["amount"] += total_amount_dp_due

            # sum all payments with payment type monthly_payment
            if (("endorsementUid" in quote) and quote["status"] == "activated") or ("endorsementUid" not in quote):
                
                print("Total Monthly Payments: ", total_monthly_payments)
                
                if total_monthly_payments <= 0 or total_monthly_payments is None:
                    monthly_payment_count = float(0.0)
                    monthly_payment_remainder = float(0.0)
                else:
                    # Calculate the number of monthly payments made
                    monthly_payment_count = float(total_monthly_payments) // monthly_payment
                    # Save the remainder of the division
                    monthly_payment_remainder = float(total_monthly_payments) % monthly_payment

                print("Monthly Payment Count: ", monthly_payment_count)
                print("Monthly Payment Remainder: ", monthly_payment_remainder)

                number_of_monthly_payments_due = self.calculate_months_payment_due(first_payment_due)
                number_of_monthly_payments_past_due = self.calculate_months_payment_past_due(number_of_monthly_payments_due, monthly_payment, total_monthly_payments)
                
                print("Number of Monthly Payments Due: ", number_of_monthly_payments_due)
                print("Number of Monthly Payments Past Due: ", number_of_monthly_payments_past_due)

                if monthly_payment < 0:
                    return_due = number_of_monthly_payments_due * monthly_payment

                    if not any(d["due_date"] == "past_due" for d in amounts_due):
                        amounts_due.append({
                            "due_date": "past_due",
                            "type": "late_payment",
                            "amount": float(return_due)
                        })
                    else:
                        for item in amounts_due:
                            if item["due_date"] == "past_due":
                                item["amount"] += float(return_due)  

                else:
                    total_due = float(number_of_monthly_payments_due) * monthly_payment
                    if total_due <= total_monthly_payments:
                        total_past_due = 0
                        total_monthly_payments = float(total_monthly_payments) - total_due
                    else:
                        total_past_due = total_due - (monthly_payment_count * monthly_payment) - monthly_payment_remainder
                        total_monthly_payments = float(0.0)
                    
                    print("Total Due: ", total_due)
                    print("Total Past Due: ", total_past_due)

                    next_due_date = first_payment_due + relativedelta(months=number_of_monthly_payments_due)

                    print("Next Due Date: ", next_due_date)
                    
                    total_amount_monthly_payments_past_due = number_of_monthly_payments_past_due * monthly_payment
                    total_amount_monthly_payments_due = (number_of_monthly_payments_due - number_of_monthly_payments_past_due) * monthly_payment

                    print("Total Amount Monthly Payments Past Due: ", total_amount_monthly_payments_past_due)
                    print("Total Amount Monthly Payments Due: ", total_amount_monthly_payments_due)
                    
                    if total_past_due > 0:
                        if not any(d["due_date"] == "past_due" for d in amounts_due):
                            amounts_due.append({
                                "due_date": "past_due",
                                "type": "late_payment",
                                "amount": float(total_past_due)
                            })
                        else:
                            for item in amounts_due:
                                if item["due_date"] == "past_due":
                                    item["amount"] += float(total_past_due)   

                    if not any(d["due_date"] == next_due_date for d in amounts_due):
                        amounts_due.append({
                            "due_date": next_due_date,
                            "type": "monthly_payment",
                            "amount": monthly_payment
                        })
                    else:
                        for item in amounts_due:
                            if item["due_date"] == next_due_date:
                                item["amount"] += monthly_payment

                print("Amounts Due: ", amounts_due)

                total_monthly_payments = round(total_monthly_payments, 2)

            # total_amount_dp_due > 0 and effective date is in the past
            #effective_date = datetime.strptime(self.application["policies"][0]["effectiveDate"], "%Y-%m-%d").date()
            next_due_date_plus_25_days = next_due_date + relativedelta(days=25)
            
            if total_amount_dp_due > 0 and next_due_date_plus_25_days < datetime.today().date():
                if not any(d["type"] == "monthly_payment" for d in amounts_due):
                    amounts_due.append({
                        "due_date": "due_now",
                        "type": "monthly_payment",
                        "amount": float(monthly_payment)
                    })
                else:
                    for item in amounts_due:
                        if item["type"] == "monthly_payment":
                            item["due_date"] = "due_now"
                            item["amount"] = float(monthly_payment)

            quote_info = {
                "quoteUid": quote["uid"],
                "endorsementUid": quote["endorsementUid"] if "endorsementUid" in quote else None,
                "quoteNumber": quote["quoteNumber"],
                "accountNumber": quote["accountNumber"] if "accountNumber" in quote else None,
                "providerShortName": quote["providerShortName"],
                "downPayment": quote["quoteTerms"]["dueAtSigning"],
                "downPaymentOpen": down_payment_open,
                "monthlyPayment": quote["quoteTerms"]["paymentAmount"] if (("endorsementUid" in quote) and quote["status"] == "activated") or ("endorsementUid" not in quote) else 0,
                "monthlyPaymentPastDue": total_amount_monthly_payments_past_due,
                "next_due_date": next_due_date,
                "pfa": pfa,
                "agreements": quote["agreements"]
            }

            print("Quote Info: ", quote_info)

            down_payment_open = 0
            total_amount_monthly_payments_past_due = 0

            quotes_info.append(quote_info)     
        
        # check if there are late fees
        late_fees = self.get_late_fees(self.application["id"])
        if late_fees > 0:
            if not any(d["type"] == "late_payment" for d in amounts_due):
                amounts_due.append({
                    "due_date": "past_due",
                    "type": "late_payment",
                    "amount": late_fees
                })
            else:
                for item in amounts_due:
                    if item["type"] == "late_payment":
                        item["amount"] += late_fees

        # check amounts_due for late_payment type, and if amount is below 0, remove it
        for amount in amounts_due:
            if amount["type"] == "late_payment" and amount["amount"] <= 0:
                amounts_due.remove(amount)

        print("Amounts Due: ", amounts_due)
        
        next_monthly_payment = sum(quote_info["monthlyPayment"] for quote_info in quotes_info)
        while total_monthly_payments > 0:
            
            if total_monthly_payments >= next_monthly_payment:
                # add a month to the due date for monthly_payment in amounts_due
                for amount in amounts_due:
                    if amount["type"] == "monthly_payment":
                        if isinstance(amount["due_date"], str):
                            # Parse the string to a datetime object
                            current_due_date = datetime.strptime(amount["due_date"], "%Y-%m-%d").date()
                            # Add one month
                            new_due_date = current_due_date + relativedelta(months=1)
                            # Update the due_date in the dictionary
                            amount["due_date"] = new_due_date.strftime("%Y-%m-%d")
                        elif isinstance(amount["due_date"], date):
                            # If due_date is already a datetime object
                            new_due_date = amount["due_date"] + relativedelta(months=1)
                            amount["due_date"] = new_due_date.strftime("%Y-%m-%d")
                        else:
                            # Handle unexpected data types
                            print(f"Unexpected due_date format: {amount['due_date']}")

                for quote_info in quotes_info:
                    due_date = quote_info["next_due_date"]
                    if isinstance(due_date, date):
                        # If due_date is a datetime.date object
                        new_due_date = due_date + relativedelta(months=1)
                        quote_info["next_due_date"] = new_due_date.strftime("%Y-%m-%d")
                    else:
                        # Handle unexpected data types
                        print(f"Unexpected due_date format: {quote_info["next_due_date"]}")
                
                total_monthly_payments = float(total_monthly_payments) - float(next_monthly_payment)
            
            else:
                # check if the amount is equal to a monthlyPayment in quotes_info
                equal_payment_found = False
                for quote_info in quotes_info:
                    if quote_info["monthlyPayment"] == total_monthly_payments:
                        # add a month to the due date for monthly_payment in amounts_due
                        due_date = quote_info["next_due_date"]
                        if isinstance(due_date, date):
                            # If due_date is a datetime.date object
                            new_due_date = due_date + relativedelta(months=1)
                            quote_info["next_due_date"] = new_due_date.strftime("%Y-%m-%d")
                        else:
                            # Handle unexpected data types
                            print(f"Unexpected due_date format: {quote_info["next_due_date"]}")
                        equal_payment_found = True

                    if equal_payment_found:
                        break
                    
                for amount in amounts_due:
                    if amount["type"] == "monthly_payment":
                        amount["amount"] = float(next_monthly_payment) - float(total_monthly_payments)
                        break

                total_monthly_payments = 0
            
        # Add all paid fees to the total_monthly_payments
        #paid_fees = self.get_late_fees(self.application["id"], paid=True)
        #for amount in amounts_due:
        #    if amount["type"] == "monthly_payment":
        #        amount["amount"] += Decimal(paid_fees)
        #       break
        
        is_quote = True
        if application_account_number:
            is_quote = False
        
        # retrieve fees for each amount in amounts and add them to the amounts
        for amount in amounts_due:
            fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], amount["amount"], is_quote=is_quote)
            amount["fees"] = fees

        #financing_details = {
        #    "down_payment": down_payment,
        #    "amount_financed": amount_financed,
        #    "number_of_payments": number_of_payments,
        #    "monthly_payment": monthly_payment,
        #    "pfa": pfa
        #}

        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False

        amount = float(0.0)
        fees = {}
        total = {}
        
        print("Custom Amount: ", custom_amount)
        if custom_amount:
            amount = custom_amount
            fees = fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], custom_amount, is_quote=is_quote)
            total = {
                "cc": Decimal(amount) + Decimal(fees["creditCardPayerFee"]),
                "ach": Decimal(amount) + Decimal(fees["achPayerFee"])
            }

        payment_info = {
            "amount": amount,
            "fees": fees,
            "total": total,
            "quotes_info": quotes_info,
            "amounts_due": amounts_due,
            "financing_details": financing_details,
            "application_quote_number": application_quote_number,
            "application_account_number": application_account_number,
            "payment_history": payment_history,
            "autopay": autopay
        }

        return payment_info
    
    def calculate_amounts(self, payment_type, payment_method, custom_amount=None):
        amounts_due = self.calculated_data["amounts_due"]

        method = "achPayerFee" if payment_method == "ACH" else "creditCardPayerFee"

        down_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        monthly_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        late_payment = {
            "amount": float(0.0),
            "fee": float(0.0)
        }

        amount = float(0.0)
        fee = float(0.0)

        if custom_amount:
            amount = custom_amount
            fee = float(amount) * 0.03
            return {
                "amount": amount,
                "fee": fee
            }
        
        for amount_due in amounts_due:
            if amount_due["type"] == "down_payment":
                down_payment["amount"] = float(amount_due["amount"])
                down_payment["fee"] = float(amount_due["fees"][method])
            elif amount_due["type"] == "monthly_payment":
                monthly_payment["amount"] = float(amount_due["amount"])
                monthly_payment["fee"] = float(amount_due["fees"][method])
            elif amount_due["type"] == "late_payment":
                late_payment["amount"] = float(amount_due["amount"])
                late_payment["fee"] = float(amount_due["fees"][method])

        if payment_type == "recurring_scheduled":
            amount = monthly_payment["amount"]
            fee = monthly_payment["fee"]
        elif payment_type == "down_payment":
            amount = down_payment["amount"]
            fee = down_payment["fee"]
        elif payment_type == "monthly_payment":
            amount = monthly_payment["amount"]
            fee = monthly_payment["fee"]
        elif payment_type == "late_payment":
            amount = late_payment["amount"]
            fee = late_payment["fee"]
        elif payment_type == "monthly_down_payment":
            amount = down_payment["amount"] + monthly_payment["amount"]
            fee = down_payment["fee"] + monthly_payment["fee"]
        elif payment_type == "late_payment":
            amount = late_payment["amount"]
            fee = late_payment["fee"] + monthly_payment["fee"]
        elif payment_type == "total_payment":
            amount = down_payment["amount"] + monthly_payment["amount"] + late_payment["amount"]
            fee = down_payment["fee"] + monthly_payment["fee"] + late_payment["fee"]
        
        return {
            "amount": amount,
            "fee": fee
        }
    
    def get_quote_uid_for_payment(self, amount, payment_type):
        quote_uid = None
        
        for quote_info in self.calculated_data["quotes_info"]:
            if payment_type == "down_payment":
                if quote_info["downPaymentOpen"] == amount:
                    quote_uid = quote_info["quoteUid"]
                    break
            if payment_type == "monthly_payment":
                if quote_info["monthlyPayment"] > 0:
                    quote_uid = quote_info["quoteUid"]
                    break
            
        
        return quote_uid
    
    def get_late_fees(self, application_id, paid=False):
        late_fees = float(0.0)
        
        fees_data = (
            self.db.query(ApplicationPaymentFees)
            .filter(
                ApplicationPaymentFees.application_id == application_id,
                ApplicationPaymentFees.paid == paid,
                ApplicationPaymentFees.deleted_at.is_(None)
            )
            .options(
                joinedload(ApplicationPaymentFees.fee)
            )
        )

        for fee_data in fees_data:
            if fee_data.fee.fee_type_id == Constants.FEETYPE_LATE:
                late_fees += float(fee_data.fee.amount)
        
        return late_fees
    
    async def push_payment(self, body_data):
        print("Pushing Payment: ", body_data)

        token_response = self.payment_service.create_token(self.payment, body_data)
        if not token_response["success"]:
            return {
                "success": False,
                "message": token_response["message"]
            }
        token = token_response["token"]
        self.payment_service.validate_token(token)

        body_data["token"] = token
        body_data["payment"] = self.payment
        
        response = await self.payment_service.make_payment(body_data)
        if response.get("success", False):
            
            # Push Invoice Receipt
            push_data = {
                "transaction_id": response["transaction_id"],
                "payer": self.application["insured"]["contact"]["name"],
                "emailAddress": self.application["insured"]["contact"]["email"],
                "accountNumber": body_data["account_number"],
                "paidAmount": body_data["total_amount"],
                "paymentType": body_data["payment_type"],
                "postalCode": body_data["postal_code"],
            }
            print("Push Invoice Receipt Data: ", push_data)

            slack_util = Slack()
            try:
                push_response = await self.payment_service.push_invoice_receipt(push_data)
            
                if not push_response["success"]:
                    slack_message = f"Push Invoice Receipt for transaction_id {response["transaction_id"]} Error: {push_response["message"]}"
                    slack_util.send_message(slack_message, "#phoenix-prod-errors")
            except Exception as e:
                print(f"Error Pushing Invoice Receipt: {e}")
                slack_message = f"Push Invoice Receipt for transaction_id {response["transaction_id"]} Error: {e}"
                slack_util.send_message(slack_message, "#phoenix-prod-errors")
            
            return {
                "success": True,
                "transaction_id": response["transaction_id"],
                "token": token,
                "message": "Payment Processed Successfully."
            }
        else:
            return {
                "success": False,
                "message": response["message"]
            }

    
    async def send_payment_details(self, payment_details, flag: bool, unsubscribe_link: str):
        print("Send Payment Details: ", payment_details)
        print("Flag: ", flag)
        print("Unsubscribe Link: ", unsubscribe_link)

        import json
        email_queue = EmailQueue()

        if flag:
            print("Sending mail... ")
            agent = self.db.query(Agency.name).join(Application, Agency.agency_uid == Application.agency_uid).filter(Application.id == payment_details["body"]["application_id"]).first()
            insured = self.db.query(Insured.name).join(Application, Insured.insured_uid == Application.insured_uid).filter(Application.id == payment_details["body"]["application_id"]).first()
            external_identifiers = self.db.query(Quote.external_identifiers).join(Application, Quote.application_id == Application.id).filter(Application.id == payment_details["body"]["application_id"]).first()
            json_string = external_identifiers[0]
            json_string = json_string.replace("'", '"')
            quote_data = json.loads(json_string)

            # setting dynamic values for quote
            quote_field = ""
            quote_value = ""
            if "AccountNumber" in quote_data:
                quote_field = "Account Number"
                quote_value = quote_data["AccountNumber"]
            else:
                quote_field = "Quote Number"
                quote_value = quote_data["QuoteNumber"]




            # Mail content
            send_to = payment_details["to"]
            subject = payment_details["subject"]
            content = email_body.format(
                agent_name=agent[0],
                insurd_name=insured[0],
                agent_email=payment_details["to"],
                quote_field = quote_field,
                quote_value = quote_value,
                payment_amount=payment_details['body']["payment_amount"],
                payment_method=payment_details['body']["payment_method"],
                payment_type=payment_details['body']["payment_type"],
                fees=payment_details['body']["fees"],
                quote_uid=payment_details['body']["quote_uid"],
                unsubscribe_url=unsubscribe_link
            )
            print({
                "sender": send_to,
                "agent": agent,
                "agent_name": agent[0],
                "insured": insured,
                "insured_name": insured[0],
            })

            email_queue.send_message(recipient=send_to, subject=subject, body=content)

        else:
            return None
        
    async def application_payment_information(self):
        application_id = self.application["id"]
        print(f"Application ID: {application_id}")

        payment_history = await self.get_payment_history()
        
        quote_service = QuoteService(self.db)
        quotes = quote_service.get_quotes_by_application_id(application_id)

        provider_service = None

        financing_details = {
            "down_payment": 0.0,
            "amount_financed": 0.0,
            "monthly_payment": 0.0,
            "number_of_payments": 0
        }

        payment_details = {
            "quote_uid": None,
            "amount_due": {},
            "current_amount_due": {},
            "late_fee": 0.0,
            "cancellation_fee": 0.0,
            "next_payment_due_date": None,
        }

        account_number = None
        payment_quote_uid = None
        current_amount_due_type = None
        next_payment_due_date = None
        quote_information = []

        if self.application["status"] == "pendingApproval":
            current_amount_due_type = "pending_approval"
        else:
            for quote in quotes:
                if quote.status == "created" or quote.status == "selected":
                    break
                
                print("Quote UID: ", quote.quote_uid)
                
                external_identifiers = quote.external_identifiers
                if external_identifiers:
                    external_identifiers = external_identifiers.replace("'", '"')
                    quote.external_identifiers = json.loads(external_identifiers)
                else:
                    quote.external_identifiers = {}

                if "AccountNumber" in quote.external_identifiers:
                    account_number = quote.external_identifiers["AccountNumber"]
                    # Only set the payment_quote_uid if it is not already set
                    # If it is set, it means we have an endorsement that needs the DP to be processed for
                    if payment_quote_uid is None:
                        payment_quote_uid = quote.quote_uid
                
                if "QuoteNumber" in quote.external_identifiers:
                    quote_number = quote.external_identifiers["QuoteNumber"]
                
                quote_info = {
                    "quote_uid": quote.quote_uid,
                    "quote_number": quote_number,
                    "quote_id": quote.quote_id,
                    "status": quote.status,
                    "is_endorsement": True if quote.endorsement_uid else False,
                    "endorsement_uid": quote.endorsement_uid,
                    "pfa_url": quote.quote_url,
                    "down_payment_amount_due": 0,
                    "monthly_payment_amount": 0
                }

                if quote.status == "accepted" or (quote.status == "activated" and quote.endorsement_uid):
                    provider_service = ProviderService(self.db, quote.provider)
                    quote_details = await provider_service.get_quote_details(quote_number)

                    print("Quote Details: ", quote_details)
                    
                    quote_info["monthly_payment_amount"] = float(quote_details["payment_amount"])
                    quote_info["down_payment_amount"] = float(quote_details["down_payment"])

                    # filter payment history for down payments
                    down_payment_history = [
                        payment for payment in payment_history
                        if payment.payment_type == "down_payment" and payment.quote_uid == quote.quote_uid
                    ]
                    down_payment_history = sum(payment.payment_amount for payment in down_payment_history) if down_payment_history else 0
                    print("Down Payment History: ", down_payment_history)
                    
                    if down_payment_history:
                        quote_info["down_payment_amount_due"] = quote_info["down_payment_amount"] - float(down_payment_history)
                    else:
                        quote_info["down_payment_amount_due"] = quote_info["down_payment_amount"]
                    
                    if quote_info["down_payment_amount_due"] > 0:
                        
                        dp_amount_due = quote_info["down_payment_amount_due"]
                        first_payment_due_minus_5 = quote.first_payment_due - relativedelta(days=5)
                        
                        if first_payment_due_minus_5 < datetime.today().date():
                            # if the due date is past due, set the type to late_payment
                            current_amount_due_type = "down_payment_plus"
                            dp_amount_due += quote_details["payment_amount"]
                        elif quote.endorsement_uid:
                            current_amount_due_type = "endorsement_down_payment"
                        else:
                            current_amount_due_type = "down_payment"
                        payment_quote_uid = quote.quote_uid
                        payment_details["quote_uid"] = quote.quote_uid
                        payment_details["current_amount_due"]["amount"] = float(dp_amount_due)
                    else:
                        current_amount_due_type = "monthly_payment"
                        
                    # if this is the original quote, the payment amount is the monthly payment.  
                    # This can be overwritten if we pull the details from the account if we have an account number
                    if not quote.endorsement_uid:
                        payment_details["amount_due"]["amount"] = quote_details["payment_amount"]

                    quote_information.append(quote_info)

                    if not quote.endorsement_uid:
                        financing_details["down_payment"] = quote_details["down_payment"]
                        financing_details["amount_financed"] = quote_details["amount_financed"]
                        financing_details["monthly_payment"] = quote_details["payment_amount"]
                        financing_details["number_of_payments"] = quote_details["number_of_payments"]

            if account_number and payment_details["current_amount_due"].get("amount") is None:
                # Get account details from provider_service
                account_details = await provider_service.get_account_details(account_number)
                print("Account Details: ", account_details)

                if account_details:
                    payment_details["quote_uid"] = payment_quote_uid
                    payment_details["amount_due"]["amount"] = account_details["payment_amount"]
                    payment_details["current_amount_due"]["amount"] = float(account_details["current_amount_due"])
                    payment_details["late_fee"] = account_details["late_fee"]
                    payment_details["cancellation_fee"] = account_details["cancellation_fee"]

                    next_payment_due_date = account_details["next_payment_due_date"]
                    if next_payment_due_date < datetime.today().date():
                        current_amount_due_type = "late_payment"
        
        is_quote = True if account_number else False
        fees = await self.payment_service.get_transaction_fees(quote.provider.short_name, payment_details["amount_due"]["amount"], is_quote=is_quote)
        
        print("Fees: ", fees)

        payment_details["amount_due"]["ach_fee"] = fees["achPayerFee"]
        payment_details["amount_due"]["credit_card_fee"] = fees["creditCardPayerFee"]

        fees = await self.payment_service.get_transaction_fees(quote.provider.short_name, payment_details["current_amount_due"]["amount"], is_quote=is_quote)
        
        print("Fees: ", fees)

        payment_details["current_amount_due"]["ach_fee"] = fees["achPayerFee"]
        payment_details["current_amount_due"]["credit_card_fee"] = fees["creditCardPayerFee"]


        
        payment_information = {
            "application_uid": self.application["uid"],
            "account_number": account_number,
            "quote_uid": payment_details["quote_uid"],
            "amount_due": payment_details["amount_due"],
            "late_fee": payment_details["late_fee"],
            "cancellation_fee": payment_details["cancellation_fee"],
            "current_amount_due": payment_details["current_amount_due"],
            "current_amount_due_type": current_amount_due_type,
            "due_date": next_payment_due_date,
            "financing_details": financing_details,
            "quotes": quote_information
        }

        return payment_information