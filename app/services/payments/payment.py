from decimal import Decimal
import json
import os
import math
import json
from fastapi import Request
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_, text, desc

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

from app.core.log import logger

from app.utils.email import EmailQueue
from app.utils.exceptions import GeneralException
from app.utils.constants import Constants
from app.utils.slack import Slack

from app.templates.payment_notification import email_body
from app.templates.failed_payment_notification import failure_email_template

# Constants for Streetsmart Agency
STREETSMART_DOMAIN = 'streetsmart.insurance'
STREETSMART_AGENCY_HELLO_EMAIL = 'hello@streetsmart.insurance'

class PaymentService:
    """
    Class to handle the payment service.
    """
    
    slack_util = Slack()
    
    def __init__(self, db: Session, application=None, accepted_quote=None, payment_service=None):
        self.db = db
        self.application = application
        self.accepted_quote = accepted_quote
        self.payment_service = payment_service
        self.provider_uid = accepted_quote.provider_uid
    
    @classmethod
    async def create(cls, db, application_uid):
        """
        This class method creates an instance of PaymentService.

        The method will retrieve the application details using the provided `application_uid`,
        As well as the accepted quote details for that application.
        Finally, it initializes the payment service for the payment provider, based on the provider UID from the accepted quote.

        Args:
            application_uid (str): The unique identifier of the application whose disbursements are to be fetched.
            db (Session): The database session dependency to interact with the database.

        Returns:
            An instance of PaymentService initialized with the application, accepted quote details and the .

        Raises:
            None
        """
        
        logger.info("Creating Payment Service", extra={"application_uid": application_uid})
        
        if not application_uid:
            slack_message = "application_uid cannot be None when initializing PaymentService"
            await cls.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return None

        application_service = ApplicationService(db)
        application = await application_service.get(application_uid, with_id=True)
        if not application:
            return None

        logger.debug("Application Found", extra={"application": application})
        
        application_id = application["id"]
        
        quote_service = QuoteService(db)
        quotes = quote_service.get_quotes_by_application_id(application_id)

        # Get the accepted quote
        accepted_quote = None
        for quote in quotes:
            if quote.status == "accepted":
                accepted_quote = quote
                break

        logger.debug("Accepted Quote", extra={"accepted_quote": accepted_quote})

        # Initialize payment service if a provider UID exists
        payment_service = None
        if accepted_quote and accepted_quote.provider_uid:
            payment_service_instance = cls(db, application, accepted_quote)
            payment_service = payment_service_instance.initialize_payment_service()

        return cls(db, application, accepted_quote, payment_service)

    def initialize_payment_service(self):
        """
        This method initializes the payment service for the payment provider, based on the provider UID from the accepted quote.

        Args:
            None

        Returns:
            An instance of the payment service for the specific payment provider.

        Raises:
            None
        """
        
        # EPAY
        # ================================================
        if self.provider_uid == Constants.PROVIDER_STETSON \
        or self.provider_uid == Constants.PROVIDER_AGILE \
        or self.provider_uid == Constants.PROVIDER_CAPITAL:
            
            return EPayService(self.db, self.application)
        
        # ONE Inc.
        # ================================================
        if self.provider_uid == Constants.PROVIDER_SIUPREM:
            return OneIncService(self.db, self.application)
        
        # First Link.
        # ================================================
        if self.provider_uid == Constants.PROVIDER_FIRSTLINK:
            return FirstLinkPaymentService(self.db, self.application)
    
    async def get_payment_information(self, custom_amount):
        """
        This method collects the payment information for the application.

        It retrieves all the necessary details needed for the insured's payment page.

        This method has the option to pass in a custom amount.
        If done so, the fees will be calculated based on the custom amount provided.  If not, the current amount due will be used.

        Args:
            custom_amount (float): The custom amount to be used for the payment, if applicable.

        Returns:
            A dictionary containing all the payment information for the application, including:
            - application_uid:      The unique identifier of the application.
            - policies:             The policies associated with the application.
            - status:               The current status of the application.
            - insured:              The insured details associated with the application.
            - provider:             The short name of the provider for the accepted quote.
            - provider_name:        The full name of the provider for the accepted quote.
            - autopay:              A boolean indicating if autopay is enabled for the application.
            - payment_details:      A dictionary containing payment details such as quote_uid, amount_due, current_amount_due, late_fee, cancellation_fee, and next_payment_due_date.
            - payment_histories:    A list of payments made associated with the application.
            - agency:               A dictionary containing agency details such as uid, name, email, address, city, state, and zip.
            - custom_amount:        The custom amount for the application, if applicable.

        Raises:
            None
        """
        
        logger.info("Getting Payment Information", extra={"custom_amount": custom_amount})
        
        application_service = ApplicationService(self.db)
        self.application = await application_service.get(self.application["uid"], with_id=True)

        logger.info("Application", extra={"application": self.application})
        
        if not self.application:
            return None 

        agency = (
            self.db.query(Agency)
            .filter(
                Agency.agency_uid == self.application["agencyUid"],
            )
            .first()
        )

        payment_information = await self.application_payment_information()

        payment_history = (
            self.db.query(ApplicationPayment)
            .filter(
                ApplicationPayment.application_id == self.application["id"],
                ApplicationPayment.deleted_at.is_(None)
                    )
            .order_by(ApplicationPayment.created_at.desc())
            
        )

        # if we find a record with payment_type 'recurring_scheduled', that means autopay is enabled for this application
        autopay = True if payment_history.filter(ApplicationPayment.payment_type == 'recurring_scheduled').first() else False
        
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
            "autopay": autopay,
            "payment_details": payment_information,
            "payment_histories": payment_history.filter(
                ApplicationPayment.payment_type!="recurring_scheduled").all(),
            "agency": agency_details,
            "custom_amount": self.application["customAmount"]
        }
    
    async def get_payment_history(self):
        """
        This method retrieves the payment history for the application.
        Records for Autopay (recurring_scheduled) are not included in the payment history.

        Args:
            None

        Returns:
            A list of ApplicationPayment objects representing the payment history for the application.

        Raises:
            None
        """
        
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
        """
        This method processes a payment made.  
        This could also be setting up Autopay for an application.

        Args:
            payment (PaymentRequestDTO): The payment request data transfer object containing the payment details.
            request (Request): The FastAPI request object containing headers and other request data.

        Returns:
            A dictionary containing the success status and message of the payment processing.

        Raises:
            GeneralException: If the paid amount is less than or equal to zero, or if the transaction ID is not provided for FirstLink Onetime CC payment.
        """
        
        logger.info("Making Payment", extra={"payment": payment, "request": request})
        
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
        
        # All payment information is collected to be used in the payment processing.
        # This includes getting the application id and uid, the quote uid for which the payment is being made, ...
        payment_info = await self.application_payment_information()
        
        logger.debug("Payment Info", extra={"payment_info": payment_info})

        # We retrieve the transaction fees from the Payment Provider.
        fees = await self.payment_service.get_transaction_fees(self.application["quotes"][0]["providerShortName"], paid_amount)
        fee = float(fees["achPayerFee" if self.payment.payment_method == "ACH" else "creditCardPayerFee"])
        
        total_amount = float(paid_amount) + float(fee)
        
        # schedule_id: This is used for recurring payments, such as autopay.
        # transaction_id: This is used for one-time payments, such as down payments or monthly payments.
        schedule_id = None
        transaction_id = None

        if payment.first_cc:
            if not payment.transaction_id:
                raise GeneralException(status_code=500, detail='transaction_id should be provided for FirstLink Onetime CC payment')
        
        user_ip = request.headers.get("X-User-IP")
        
        # Payment values are collected to be sent to the Payment Provider.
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
        
        # Payment data is collected to be saved in the database.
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
            
        logger.debug("Payment Type", extra={"payment_type": self.payment.payment_type})
        logger.debug("Payment Service", extra={"payment_service": self.payment_service})
        
        # Checking payment type and according to that sending payments to the Payment Provider.
        # Different payment types are:
        # - down_payment: This is the initial payment made towards the application.
        # - down_payment_plus: This is the initial payment made towards the application, plus the first monthly payment.  
        #                      This will happen in case the down payment is made less than 5 days before the first payment due date.
        # - endorsement_down_payment: This is the down payment made for an endorsement.
        # - late_payment: This is a late payment made towards the monthly installments of the application.
        # - monthly_payment: This is a payment towards the monthly installments of the application.
        # - recurring_scheduled: This is used for setting up autopay for the application.

        if self.payment.payment_type != "recurring_scheduled":
            if payment.notes:
                payment_values["comments"] = payment.notes
            
            # If the payment is a down payment, we need to collect information about the quote we are making the down payment for.
            # This could be the initial down payment, or a down payment for an endorsement, which will be different quote_uids.
            
            if self.payment.payment_type == "down_payment" or self.payment.payment_type == "down_payment_plus" or self.payment.payment_type == "endorsement_down_payment":
                endorsment_uid = None
                for quotes in payment_info["quotes"]:
                    if quotes["quote_uid"] == self.payment.quote_uid:
                        quote_id = quotes["quote_id"]
                        endorsment_uid = quotes["endorsement_uid"]
                        down_payment_amount = quotes["down_payment_amount_due"]
                        monthly_payment_amount = quotes["monthly_payment_amount"]
                        break
                
                payment_data["endorsement_uid"] = endorsment_uid

                payment_values["payment_type"] = "down"
                payment_values["account_number"] = quote_id
            
            # In case of monthly payments, we only need to update the account_number in the payment_values.
            else:
                payment_values["account_number"] = payment_info["account_number"]

            
            # If a CC payment was done for FIRST insurance, we do not have to handle the actual payment processing.
            # This processing is done through a widget on the Frontend.  We only need the transaction_id to save the payment in the database.
            if payment.first_cc:
                transaction_id = payment.transaction_id
                token_res = None
            else:
                # Excecute the actual payment through the Payment Provider service.
                payment_response = await self.push_payment(payment_values)

                if not payment_response["success"]:
                    return payment_response
                
                transaction_id = payment_response["transaction_id"]
                token_res = payment_response["token"]

            # Here we save the payment data to the database.
            if self.payment.payment_type == "down_payment_plus":
                # We need to add 2 payments to the database:
                # 1. The down payment amount
                payment_data["token_id"] = token_res
                payment_data["transaction_id"] = transaction_id
                payment_data["payment_type"] = "down_payment"
                payment_data["payment_amount"] = down_payment_amount
                self.add_new_payment(payment_data)

                # 2. The monthly payment amount
                payment_data["payment_type"] = "monthly_payment"
                payment_data["payment_amount"] = monthly_payment_amount
                self.add_new_payment(payment_data)
            else:
                # For other payment types, we only need to add one payment to the database and use the payment_type from the request.
                # 1 exception is endorsement down payment, which we need to save as a down payment.  We make the distinction by saving the endorsement_uid in case of endorsement down payment.
                if self.payment.payment_type == "endorsement_down_payment":
                    payment_data["payment_type"] = "down_payment"
                
                payment_data["token_id"] = token_res
                payment_data["transaction_id"] = transaction_id
                self.add_new_payment(payment_data)

        
        elif self.payment.payment_type == "recurring_scheduled":
            # Setting up autopay for the application through the Payment Provider service.
            
            # Steps to setup autopay:
            # 1. Create a token for the payment using the Payment Provider service.
            # 2. Validate the token created.
            # 3. Process the payment using the Payment Provider service.

            payment_values["payment_type"] = "installment"
            payment_values["account_number"] = payment_info["account_number"]

            # In case of FIRST, we do not have to handle the actual processing of the autopay
            # This is done through a widget on the Frontend.  We only need the schedule_id to save the payment in the database.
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

                schedule_id = autopay_response["schedule_id"]

                payment_data["token_id"] = token
                payment_data["payment_type"] = "recurring_scheduled"
                payment_data["schedule_id"] = schedule_id
                payment_data["payment_amount"] = 0
                payment_data["fees"] = 0
                self.add_new_payment(payment_data)

                if not autopay_response["success"]:
                    return autopay_response
                
                schedule_id = autopay_response["schedule_id"]
        
        # Send Slack Message for received payment
        payment_type = self.payment.payment_type.replace("_", " ").title()
        slack_util = Slack()
        slack_message = f"{payment_type} received for Quote: {self.application["quotes"][0]["uid"]} ({self.application["insured"]["contact"]["name"]})"
        slack_util.send_message(slack_message, "#portal-accepted-quotes")     
        
        # Send Email with payment details to the broker on file for the application.
        # In case the broker email is from Streetsmart Agency, we send it to the Streetsmart Agency Hello email.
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
    
    def add_new_payment(self, payment_data):
        """
        This method adds a single payment to the DB.  

        Args:
            payment_data (dict): A dictionary containing the payment data to be added to the database.

        Returns:
            None

        Raises:
            None
        """
        logger.debug("Adding New Payment", extra={"payment_data": payment_data})
        
        new_payment = ApplicationPayment(**payment_data)
        self.db.add(new_payment)
        self.db.commit()
    
    async def push_payment(self, body_data):
        """
        This method pushes the payment to the Payment Provider service for processing 

        Steps in this processing:
        1. Create a token for the payment using the Payment Provider service.
        2. Validate the token created.
        3. Process the payment using the Payment Provider service.
        4. If the payment is successful, push the invoice receipt using the Payment Provider service.

        Args:
            body_data (dict): A dictionary containing the payment data to be processed by the Payment Provider service.

        Returns:
            A dictionary containing the success status, transaction ID, token, and message of the payment processing.

        Raises:
            None
        """
        logger.debug("Pushing Payment", extra={"body_data": body_data})
        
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
            logger.debug("Push Invoice Receipt Data", extra={"push_data": push_data})

            slack_util = Slack()
            try:
                push_response = await self.payment_service.push_invoice_receipt(push_data)
            
                if not push_response["success"]:
                    slack_message = f"Push Invoice Receipt for transaction_id {response["transaction_id"]} Error: {push_response["message"]}"
                    slack_util.send_message(slack_message, "#phoenix-prod-errors")
            except Exception as e:
                logger.error(f"Error pushing invoice receipt: {e}", extra={"transaction_id": response["transaction_id"]})
                slack_message = f"Push Invoice Receipt for transaction_id {response["transaction_id"]} Error: {e}"
                slack_util.send_message(slack_message, "#phoenix-prod-errors")
            
            return {
                "success": True,
                "transaction_id": response["transaction_id"],
                "token": token,
                "message": "Payment Processed Successfully."
            }
        else:
            await self.notify_payment_failure(response["message"])
            return {
                "success": False,
                "message": response["message"]
            }


    async def notify_payment_failure(self, error_message: str):
        """
        This method will notify the broker about a payment failure.
        That way they can take the necessary actions to resolve the issue.

        Args:
            error_message (str): The error message to be sent to the broker.

        Returns:
            None

        Raises:
            None
        """
        logger.info("Notifying Payment Failure", extra={"error_message": error_message})
        
        email_queue = EmailQueue()

        broker_email = self.application.get('brokerEmail', '')
        _, email_addr = parseaddr(broker_email)

        # Use the Streetsmart Agency Hello email if the broker email is from Streetsmart Agency.
        # In other cases, we will use the broker email from the application.
        if email_addr.split('@')[-1].lower() == STREETSMART_DOMAIN:
            broker_email = STREETSMART_AGENCY_HELLO_EMAIL

        # Fetch agent name and insured name
        agent = self.db.query(Agency.name).join(
            Application, Agency.agency_uid == Application.agency_uid
        ).filter(Application.id == self.application["id"]).first()

        insured = self.db.query(Insured.name).join(
            Application, Insured.insured_uid == Application.insured_uid
        ).filter(Application.id == self.application["id"]).first()

        # defining the payment date
        payment_date = datetime.utcnow().strftime("%m/%d/%Y")

        agent_name = agent[0].strip() if agent else "Unknown Agent"
        insured_name = insured[0].strip() if insured else "Unknown Insured"

        subject = f"Urgent: Payment Processing Error for {insured_name} Application"

        content = failure_email_template.format(
            error_message=error_message,
            agent_name=agent_name,
            insured_name=insured_name,
            payment_date=payment_date
        )

        recipients = [broker_email, "hello@pavoinsure.com"]

        for recipient in recipients:
            email_queue.send_message(
                recipient=recipient,
                subject=subject,
                body=content
            )

    async def send_payment_details(self, sender_details, flag: bool, unsubscribe_link: str):
        """
        This method will send an email with the payment details for a transaction made.

        Args:
            sender_details (dict):  A dictionary containing the details of the sender, including:
                - to: The email address of the recipient.
                - subject: The subject of the email.
                - body: The body of the email containing payment details.
            flag (bool):            A flag indicating whether to send the email or not.
            unsubscribe_link (str): The link for the recipient to unsubscribe from future emails.

        Returns:
            None

        Raises:
            None
        """
        logger.info("Sending Payment Details", extra={"sender_details": sender_details, "flag": flag})
        email_queue = EmailQueue()

        if flag:
            logger.info("Sending Payment Details", extra={"sender_details": sender_details})

            agent = self.db.query(Agency.name).join(Application, Agency.agency_uid == Application.agency_uid).filter(Application.id == sender_details["body"]["application_id"]).first()
            insured = self.db.query(Insured.name).join(Application, Insured.insured_uid == Application.insured_uid).filter(Application.id == sender_details["body"]["application_id"]).first()
            external_identifiers = self.db.query(Quote.external_identifiers).join(Application, Quote.application_id == Application.id).filter(Application.id == sender_details["body"]["application_id"]).first()
            payment_date = self.db.query(ApplicationPayment.created_at).filter(Application.id == sender_details["body"]["application_id"]).order_by(desc(ApplicationPayment.created_at)).first()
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
            send_to = sender_details["to"]
            subject = sender_details["subject"]
            content = email_body.format(
                agent_name=agent[0],
                insured_name=insured[0],
                agent_email=sender_details["to"],
                quote_field = quote_field,
                quote_value = quote_value,
                payment_date =  payment_date[0].date(),
                payment_amount=sender_details['body']["payment_amount"],
                payment_method=sender_details['body']["payment_method"],
                payment_type=sender_details['body']["payment_type"],
                fees=sender_details['body']["fees"],
                quote_uid=sender_details['body']["quote_uid"],
                unsubscribe_url=unsubscribe_link
            )

            logger.info("Sending Email", extra={
                "recipient": send_to,
                "subject": subject,
                "content": content,
                "agent": agent,
                "insured": insured
            })

            email_queue.send_message(recipient=send_to, subject=subject, body=content)

        else:
            return None
        
    
    async def application_payment_information(self):
        """
        This method collects the payment information for the application.
        It retrieves all the necessary detail to successfully show payment data to the user, as well as to process payments.

        Args:
            None

        Returns:
            A dictionary containing the payment information for the application, including:
            - application_uid:          The unique identifier of the application.
            - account_number:           The account number associated with the application.
            - quote_uid:                The unique identifier of the quote for which the payment is being made.
            - payment_active:           A boolean indicating if the payment functionality for this Financing Provider is active.
            - amount_due:               Dict with the monthly amount due and processing fees, for this application.
            - late_fee:                 The late fee amount for the application.
            - cancellation_fee:         The cancellation fee amount for the application.
            - current_amount_due:       Dict with the current amount due and processing fees, for this application.
            - current_amount_due_type:  The payment type for the current amount due, which can be one of the following:
                - down_payment:             This is the initial payment made towards the application.
                - down_payment_plus:        This is the initial payment made towards the application, plus the first monthly payment.  
                                            This will happen in case the down payment is made less than 5 days before the first payment due date.
                - endorsement_down_payment: This is the down payment made for an endorsement.
                - late_payment:             This is a late payment made towards the monthly installments of the application.
                - monthly_payment:           This is a payment towards the monthly installments of the application.
            - due_date:                 The due date for the amount due.
            - financing_details:        A dictionary containing financing details such as down payment, amount financed, monthly payment, and number of payments.
            - quotes:                   A list of quotes associated with the application, including details such as quote_uid, quote_number, status, pfa_url, down_payment_amount_due, monthly_payment_amount, ...

        Raises:
            None
        """
        
        _, payment_history, quotes = await self.app_pay_info_fetch_payment_context()

        # pending approval early return
        if self.application["status"] == "pendingApproval":
            return self.app_pay_info_pending_approval_response()

        financing_details, payment_details = self.app_pay_info_init_structures()
        
        account_number = None
        current_amount_due_type = None
        provider_short_name = None
        quote_information = []

        # process each quote
        for quote in quotes:
            if quote.status not in ("accepted", "activated"):
                continue

            provider_short_name = quote.provider.short_name
            provider_service = ProviderService(self.db, quote.provider)
            quote_info, account_number, current_amount_due_type = await self.app_pay_info_process_quote(
                quote, payment_history, payment_details
            )
            financing_details.update(quote_info["financing"])
            payment_details["quote_uid"] = quote_info["quote_uid"]
            quote_information.append(quote_info["summary"])

        # account-level fallback if needed
        if account_number and math.isclose(payment_details["current_amount_due"]["amount"], 0.0, abs_tol=1e-9):
            acct = await provider_service.get_account_details(account_number)
            if acct:
                payment_details.update({
                    "quote_uid": payment_details["quote_uid"],
                    "amount_due": {
                        "amount": acct["payment_amount"],
                        "ach_fee": payment_details["amount_due"]["ach_fee"],
                        "credit_card_fee": payment_details["amount_due"]["credit_card_fee"]
                    },
                    "current_amount_due": {
                        "amount": acct["current_amount_due"],
                        "ach_fee": payment_details["current_amount_due"]["ach_fee"],
                        "credit_card_fee": payment_details["current_amount_due"]["credit_card_fee"]
                    },
                    "late_fee": acct["late_fee"],
                    "cancellation_fee": acct["cancellation_fee"],
                    "next_payment_due_date": acct["next_payment_due_date"]
                })
                if acct["next_payment_due_date"] < datetime.today().date():
                    current_amount_due_type = "late_payment"

        return self.app_pay_info_assemble_response(
            account_number,
            payment_details,
            financing_details,
            quote_information,
            current_amount_due_type,
            provider_short_name
        )
    
    async def app_pay_info_fetch_payment_context(self):
        """
        This method fetches the payment context for the payment information.
        
        Args:
            None

        Returns:
            A tuple containing:
            - application_id:          The unique identifier of the application.
            - payment_history:         A list of ApplicationPayment objects representing the payment history for the application.
            - quotes:                  A list of Quote objects associated with the application.

        Raises:
            None
        """
        
        application_id = self.application["id"]
        payment_history = await self.get_payment_history()
        quotes = QuoteService(self.db).get_quotes_by_application_id(application_id)
        
        return application_id, payment_history, quotes
    
    def app_pay_info_init_structures(self):
        """
        This method initializes the structures for financing details and payment details.
        
        Args:
            None

        Returns:
            A tuple containing:
            - financing_details: A dictionary containing financing details such as down payment, amount financed, monthly payment, and number of payments.
            - payment_details:   A dictionary containing payment details such as quote_uid, amount_due, current_amount_due, late_fee, cancellation_fee, and next_payment_due_date.

        Raises:
            None
        """
        
        return (
            {
                "down_payment": 0.0,
                "amount_financed": 0.0,
                "monthly_payment": 0.0,
                "number_of_payments": 0
            },
            {
                "quote_uid": None,
                "amount_due":    {"amount": 0.0, "ach_fee": 0.0, "credit_card_fee": 0.0},
                "current_amount_due": {"amount": 0.0, "ach_fee": 0.0, "credit_card_fee": 0.0},
                "late_fee": 0.0,
                "cancellation_fee": 0.0,
                "next_payment_due_date": None
            }
        )
    
    def app_pay_info_pending_approval_response(self):
        """
        This method prepares the response for the payment information when the application is in 'pendingApproval' status.
        
        Args:
            None

        Returns:
            A dictionary containing the payment information for the application:

        Raises:
            None
        """
        
        return {
            "application_uid": self.application["uid"],
            "account_number": None,
            "quote_uid": None,
            "payment_active": False,
            "amount_due": {"amount": 0.0, "ach_fee": 0.0, "credit_card_fee": 0.0},
            "late_fee": 0.0,
            "cancellation_fee": 0.0,
            "current_amount_due": {"amount": 0.0, "ach_fee": 0.0, "credit_card_fee": 0.0},
            "current_amount_due_type": "pending_approval",
            "due_date": None,
            "financing_details": {
                "down_payment": 0.0,
                "amount_financed": 0.0,
                "monthly_payment": 0.0,
                "number_of_payments": 0
            },
            "quotes": []
        }
    
    async def app_pay_info_process_quote(self, quote, payment_history, payment_details):
        """
        This method processes a quote to collect payment information.
        
        Args:
            quote (Quote): The quote object containing the details of the quote.
            payment_history (list): A list of ApplicationPayment objects representing the payment history for the application.
            payment_details (dict): A dictionary to store the payment details for the application.

        Returns:
            A tuple containing:
            - A dictionary with the quote summary, financing details, and quote_uid.
            - account_number: The account number associated with the quote.
            - due_type: The type of the current amount due, which can be one of the following:

        Raises:
            None
        """
        
        # parse identifiers
        identifiers = quote.external_identifiers or "{}"
        identifiers = identifiers.replace("'", '"')
        quote.external_identifiers = json.loads(identifiers)

        # extract account number
        acct_num = quote.external_identifiers.get("AccountNumber")
        # determine quote uid
        quote_uid = quote.quote_uid

        quote_num = quote.external_identifiers.get("QuoteNumber")

        # fetch quote details
        provider_service = ProviderService(self.db, quote.provider)
        details = await provider_service.get_quote_details(quote_num)

        # calculate down due
        down_due = details["down_payment"] - float(sum(
            p.payment_amount
            for p in payment_history
            if p.payment_type == "down_payment" and p.quote_uid == quote_uid
        ))
        
        # determine due type
        if down_due > 0:
            if (
                quote.first_payment_due and
                quote.first_payment_due - relativedelta(days=5) < datetime.today().date()
            ):
                due_type = "down_payment_plus"
            elif quote.endorsement_uid:
                due_type = "endorsement_down_payment"
            else:
                due_type = "down_payment"
            
            payment_details["current_amount_due"]["amount"] = float(down_due)
        
        elif self.application["status"] == "quoteAccepted":
            due_type = "need_signature"
        
        else:
            due_type = "monthly_payment"
            payment_details["amount_due"]["amount"] = details["payment_amount"]

        # update financing summary
        financing = {
            "down_payment": details["down_payment"],
            "amount_financed": details["amount_financed"],
            "monthly_payment": details["payment_amount"],
            "number_of_payments": details["number_of_payments"]
        }

        # collect quote summary
        summary = {
            "quote_uid": quote_uid,
            "quote_number": quote_num,
            "quote_id": quote.quote_id,
            "status": quote.status,
            "is_endorsement": bool(quote.endorsement_uid),
            "endorsement_uid": quote.endorsement_uid,
            "pfa_url": quote.quote_url,
            "down_payment_amount_due": float(down_due),
            "monthly_payment_amount": float(details["payment_amount"])
        }

        return {"summary": summary, "financing": financing, "quote_uid": quote_uid}, acct_num, due_type
    
    def app_pay_info_assemble_response(self, account_number, payment_details, financing_details, quote_information, current_amount_due_type, provider_short_name):
        """
        This method prepares the response for the payment information for the application.
        
        Args:
            account_number (str): The account number associated with the application.
            payment_details (dict): A dictionary containing the payment details for the application.
            financing_details (dict): A dictionary containing the financing details for the application.
            quote_information (list): A list of dictionaries containing the quote information for the application.
            current_amount_due_type (str): The type of the current amount due, which can be one of the following:
            provider_short_name (str): The short name of the provider for which the payment is being processed.

        Returns:
            dict: A dictionary containing the payment information for the application, including:

        Raises:
            None
        """
        
        payment_active = provider_short_name not in ("input1", "FIRSTLink")
        
        return {
            "application_uid": self.application["uid"],
            "account_number": account_number,
            "quote_uid": payment_details["quote_uid"],
            "payment_active": payment_active,
            "amount_due": payment_details["amount_due"],
            "late_fee": payment_details["late_fee"],
            "cancellation_fee": payment_details["cancellation_fee"],
            "current_amount_due": payment_details["current_amount_due"],
            "current_amount_due_type": current_amount_due_type,
            "due_date": payment_details["next_payment_due_date"],
            "financing_details": financing_details,
            "quotes": quote_information
        }
    
    """
    async def application_payment_information_tmp(self):
        
        This method collects the payment information for the application.
        It retrieves all the necessary detail to successfully show payment data to the user, as well as to process payments.

        Args:
            None

        Returns:
            A dictionary containing the payment information for the application, including:
            - application_uid:          The unique identifier of the application.
            - account_number:           The account number associated with the application.
            - quote_uid:                The unique identifier of the quote for which the payment is being made.
            - payment_active:           A boolean indicating if the payment functionality for this Financing Provider is active.
            - amount_due:               Dict with the monthly amount due and processing fees, for this application.
            - late_fee:                 The late fee amount for the application.
            - cancellation_fee:         The cancellation fee amount for the application.
            - current_amount_due:       Dict with the current amount due and processing fees, for this application.
            - current_amount_due_type:  The payment type for the current amount due, which can be one of the following:
                - down_payment:             This is the initial payment made towards the application.
                - down_payment_plus:        This is the initial payment made towards the application, plus the first monthly payment.  
                                            This will happen in case the down payment is made less than 5 days before the first payment due date.
                - endorsement_down_payment: This is the down payment made for an endorsement.
                - late_payment:             This is a late payment made towards the monthly installments of the application.
                - monthly_payment:           This is a payment towards the monthly installments of the application.
            - due_date:                 The due date for the amount due.
            - financing_details:        A dictionary containing financing details such as down payment, amount financed, monthly payment, and number of payments.
            - quotes:                   A list of quotes associated with the application, including details such as quote_uid, quote_number, status, pfa_url, down_payment_amount_due, monthly_payment_amount, ...

        Raises:
            None
        
        application_id = self.application["id"]
        logger.info("Get payment Information", extra={"application_id": application_id})
        
        # Retrieve all payments made for this application.
        payment_history = await self.get_payment_history()
        
        quote_service = QuoteService(self.db)
        quotes = quote_service.get_quotes_by_application_id(application_id)

        provider_service = None

        financing_details = {
            "down_payment": float(0.0),
            "amount_financed": float(0.0),
            "monthly_payment": float(0.0),
            "number_of_payments": 0
        }

        payment_details = {
            "quote_uid": None,
            "amount_due": {
                "amount": float(0.0),
                "ach_fee": float(0.0),
                "credit_card_fee": float(0.0)
            },
            "current_amount_due": {
                "amount": float(0.0),
                "ach_fee": float(0.0),
                "credit_card_fee": float(0.0)
            },
            "late_fee": float(0.0),
            "cancellation_fee": float(0.0),
            "next_payment_due_date": None,
        }

        account_number = None
        payment_quote_uid = None
        current_amount_due_type = None
        next_payment_due_date = None
        provider_short_name = None
        quote_information = []

        if self.application["status"] == "pendingApproval":
            # When the application is in pending approval status, we do not need any payment details, 
            # since the application is in a waiting status, without the ability to make new payments.
            current_amount_due_type = "pending_approval"
        else:
            for quote in quotes:
                if quote.status == "created" or quote.status == "selected":
                    # We only want to process quotes that are accepted or activated
                    break
                
                logger.info("Process Quote", extra={"quote_uid": quote.quote_uid})
                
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

                # Only process quotes that are accepted or activated
                # That means it is the original quote or an endorsement quote that has been accepted/activated
                # Payments can only be made for quotes that are accepted or activated
                if quote.status == "accepted" or (quote.status == "activated" and quote.endorsement_uid):
                    
                    # First, we pull the quote details from the Finance Provider service.
                    # This provides us with the latest quote details, such as payment amounts, down payments, etc.
                    provider_short_name = quote.provider.short_name
                    provider_service = ProviderService(self.db, quote.provider)
                    quote_details = await provider_service.get_quote_details(quote_number)

                    logger.debug("Quote Details", extra={"quote_details": quote_details})
                    
                    quote_info["monthly_payment_amount"] = float(quote_details["payment_amount"])
                    quote_info["down_payment_amount"] = float(quote_details["down_payment"])

                    # filter payment history for down payments made for this quote
                    down_payment_history = [
                        payment for payment in payment_history
                        if payment.payment_type == "down_payment" and payment.quote_uid == quote.quote_uid
                    ]
                    down_payments_made = sum(payment.payment_amount for payment in down_payment_history) if down_payment_history else 0
                    
                    # We subtracts made payments from the quote down payment amount.
                    # This gives us the amount due for the down payment.
                    # It's possible there is a remaining down payment amount due, when the application has custom_payments activated.
                    # In that case, if a custom payment was made for an amount less than the down payment amount, we will have a remaining amount due.
                    quote_info["down_payment_amount_due"] = quote_info["down_payment_amount"] - float(down_payments_made)
                    
                    if quote_info["down_payment_amount_due"] > 0:
                        
                        dp_amount_due = quote_info["down_payment_amount_due"]
                        current_amount_due_type = "endorsement_down_payment" if quote.endorsement_uid else "down_payment"
                        
                        if quote.first_payment_due:
                            # in case the first payment due date is less than 5 days from today, we will consider this a type down_payment_plus.
                            # This means the first payment is due in less than 5 days, and we will add the first payment amount to the down payment amount.
                            first_payment_due_minus_5 = quote.first_payment_due - relativedelta(days=5)
                            
                            if first_payment_due_minus_5 < datetime.today().date():
                                
                                current_amount_due_type = "down_payment_plus"
                                dp_amount_due += quote_details["payment_amount"]

                        payment_quote_uid = quote.quote_uid
                        payment_details["quote_uid"] = quote.quote_uid
                        payment_details["current_amount_due"]["amount"] = float(dp_amount_due)
                    
                    elif self.application["status"] == "quoteAccepted":
                        # If we do not have a down payment amount due, but the application status is still quoteAccepted,
                        # it means we are waiting for the signature to be collected.
                        payment_quote_uid = quote.quote_uid
                        current_amount_due_type = "need_signature"
                    else:
                        current_amount_due_type = "monthly_payment"
                        
                    # if this is the original quote, the payment amount is the monthly payment.  
                    # This can be overwritten if we pull the details from the account if we have an account number
                    if not quote.endorsement_uid:
                        payment_details["amount_due"]["amount"] = quote_details["payment_amount"]

                    quote_information.append(quote_info)

                    if not quote.endorsement_uid:
                        # We populate the financing details with the ones from the original quote.
                        financing_details["down_payment"] = quote_details["down_payment"]
                        financing_details["amount_financed"] = quote_details["amount_financed"]
                        financing_details["monthly_payment"] = quote_details["payment_amount"]
                        financing_details["number_of_payments"] = quote_details["number_of_payments"]

            
            # If we have an account number, that means our application is already active.
            # If at the same time, the current_amount_due is already set, that means we have to collect the Down Payment for an endorsement first.
            if account_number and payment_details["current_amount_due"].get("amount") == float(0.0):
                
                # Get account details from Finance Provider service.
                account_details = await provider_service.get_account_details(account_number)
                
                logger.debug("Account Details", extra={"account_details": account_details})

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
            
            # If the Provider has a payment service, we will fetch the transaction fees for both amount due amounts.
            if self.payment_service:
                fees = await self.payment_service.get_transaction_fees(provider_short_name, payment_details["amount_due"]["amount"], is_quote=is_quote)
                
                payment_details["amount_due"]["ach_fee"] = fees["achPayerFee"]
                payment_details["amount_due"]["credit_card_fee"] = fees["creditCardPayerFee"]

                fees = await self.payment_service.get_transaction_fees(provider_short_name, payment_details["current_amount_due"]["amount"], is_quote=is_quote)
                
                payment_details["current_amount_due"]["ach_fee"] = fees["achPayerFee"]
                payment_details["current_amount_due"]["credit_card_fee"] = fees["creditCardPayerFee"]

        payment_active = True
        # If the provider is input1 or FIRSTLink, we do not allow payments to be made.
        if provider_short_name == "input1" or provider_short_name == "FIRSTLink":
            payment_active = False
        
        payment_information = {
            "application_uid": self.application["uid"],
            "account_number": account_number,
            "quote_uid": payment_details["quote_uid"],
            "payment_active": payment_active,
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
    """