import os
from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import or_, and_

from sqlalchemy.orm import Session

from app.models.application.application import Application
from app.models.provider.provider import Provider
from app.schemas.finance_application import QuoteDTO, FinanceApplicationDTO

from app.schemas.payment import PaymentRequestDTO
from app.services.application import ApplicationService
from app.services.providers.easy2quote import Easy2QuoteService
from app.services.providers.financepro import FinanceProService
from app.services.providers.pbs import PBSService

from app.services.payments.epay import EPayService
from app.services.payments.oneinc import OneIncService

from app.services.quote import QuoteService
from app.utils.constants import Constants
from app.utils.slack import Slack

class PaymentService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, application=None, accepted_quote=None, payment_service=None):
        self.db = db
        self.application = application
        self.accepted_quote = accepted_quote
        self.payment_service = payment_service
    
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
            payment_service = payment_service_instance.initialize_payment_service(accepted_quote.provider_uid)

        return cls(db, application, accepted_quote, payment_service)

    def initialize_payment_service(self, provider_uid):
        
        # EPAY
        # ================================================
        if provider_uid == Constants.PROVIDER_STETSON \
        or provider_uid == Constants.PROVIDER_AGILE \
        or provider_uid == Constants.PROVIDER_CAPITAL:
            
            print(f"Application: {self.application}")
            return EPayService(self.db, self.application["uid"])
        
        # ONE Inc.
        # ================================================
        if provider_uid == Constants.PROVIDER_SIUPREM:
            return OneIncService(self.db, self.application["uid"])
    
    async def get_payment_information(self, custom_amount):
        
        response = await self.payment_service.get_payment_information(custom_amount)
        
        return response
    
    async def make_payment(self, payment: PaymentRequestDTO):
        
        if not payment:
            slack_message = f"Make Payment for provider {self.accepted_quote.provider_uid}: No payment DTO passed in"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        response = await self.payment_service.make_payment(payment)
        return response