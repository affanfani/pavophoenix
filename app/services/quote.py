import asyncio
import time
import os

from sqlalchemy.orm import aliased, contains_eager
from sqlalchemy import func, or_, and_

from sqlalchemy.orm import Session

from app.models.application.quote import Quote
from app.models.provider.provider import Provider
from app.schemas.finance_application import FinanceApplicationDTO

from app.schemas.quote import QuoteAgreementDTO, QuoteAgreementUrlDTO, QuoteDTO, QuoteTermsDTO
from app.services.providers.provider import ProviderService
from app.utils.exceptions import InternalException
from app.utils.strings import generate_uid
from app.utils.slack import Slack

class QuoteService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, finance_application: FinanceApplicationDTO = None):
        self.db = db
        self.finance_application = finance_application

    async def create_quotes(self):
        if self.finance_application is None:
            slack_message = f"Create Quotes: No finance application object found"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        # Retrieve list with all active providers
        providers = self.db.query(Provider).filter(Provider.active == True).all()

        if not providers:
            slack_message = f"Create Quotes: No active providers found for {self.finance_application}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
        
        quotes = []
        
        try:
            if self.finance_application.replace_existing_quotes:
                # Remove existing quotes by setting deleted_at to current datetime
                self.db.query(Quote).filter(Quote.application_uid == self.finance_application.application_uid).update({"deleted_at": func.now()})
                self.db.commit()
            else:
                # Pull latest information from existing quotes
                existing_quotes = self.db.query(Quote).filter(Quote.application_uid == self.finance_application.application_uid).all()
                if existing_quotes:
                    tasks = [self.refresh_quote(existing_quote) for existing_quote in existing_quotes]
                    refreshed_quotes = await asyncio.gather(*tasks)
                    quotes.extend(refreshed_quotes)
                    
                # remove provider from providers
                providers = [provider for provider in self.providers if provider.uid not in [quote['provider_uid'] for quote in quotes]]

            tasks = [self.create_quote(provider) for provider in providers]
            new_quotes = await asyncio.gather(*tasks)
            quotes.extend(new_quotes)
            return quotes

        except Exception as e:
            slack_message = f"Create Quotes: Error creating quotes for {self.finance_application} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False

    async def create_quote(self, provider: Provider):
        print("--------------------------------------------------")
        print(f"Create quote for provider: {provider.name}")
        print(f"Start time - Create Quote - {provider.short_name}: {time.time()}")
        # create provider service
        provider_service = ProviderService(self.db, provider=provider)

        # create quote
        quote_dto = await provider_service.create_quote(self.finance_application)

        if hasattr(quote_dto, "quote_id"):
            # New quote information
            try:
                quote_uid = generate_uid("qt")
                quote_data = {
                    "quote_uid": quote_uid,
                    "application_uid": self.finance_application.application_uid,
                    "provider_uid": provider.provider_uid,
                    "quote_id": quote_dto.quote_id,
                    "apr": quote_dto.quote_terms.apr,
                    "interest_rate": quote_dto.quote_terms.interest_rate,
                    "finance_charge": quote_dto.quote_terms.finance_charge,
                    "fee": quote_dto.quote_terms.fee,
                    "due_at_signing": quote_dto.quote_terms.due_at_signing,
                    "amount_financed": quote_dto.quote_terms.amount_financed,
                    "number_of_payments": quote_dto.quote_terms.number_of_payments,
                    "payment_amount": quote_dto.quote_terms.payment_amount,
                    "first_payment_due": quote_dto.quote_terms.first_payment_due,
                    "external_identifiers": quote_dto.external_identifiers,
                    "status": "created",
                    "quote_url": quote_dto.quote_url,
                }
                self.db.add(Quote(**quote_data))
                self.db.commit()

                quote_dto = QuoteDTO(
                    uid=quote_uid,
                    verified=False,
                    accepted=False,
                    agreements=QuoteAgreementDTO(
                        unsigned=QuoteAgreementUrlDTO(url=quote_dto.quote_url)
                    ),
                    provider=provider.provider_uid,
                    provider_short_name=provider.short_name,
                    quote_terms=QuoteTermsDTO(
                        due_at_signing=quote_dto.quote_terms.due_at_signing,
                        amount_financed=quote_dto.quote_terms.amount_financed,
                        number_of_payments=quote_dto.quote_terms.number_of_payments,
                        payment_amount=quote_dto.quote_terms.payment_amount,
                        first_payment_due=quote_dto.quote_terms.first_payment_due,
                        apr=quote_dto.quote_terms.apr
                    )
                )
            
                print("--------------------------------------------------")
                print(f"End time - Create Quote - {provider.short_name}: {time.time()}")
                return quote_dto
            except Exception as e:
                slack_message = f"Create Quote: Error creating {provider.short_name} quote for {self.finance_application.application_uid} - {e}"
                self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
                return False
        else:
            return None


    async def refresh(self, quote_uid: str = None):
        
        try:
            QuoteProvider = aliased(Provider)
            quote = self.db.query(Quote).join(
                QuoteProvider, Quote.provider_uid == QuoteProvider.provider_uid
            ).options(
                contains_eager(Quote.provider, alias=QuoteProvider)
            ).filter(
                Quote.quote_uid == quote_uid
            ).first()
            
            # create provider service
            provider_service = ProviderService(self.db, quote.provider)

            # pull latest quote information from provider
            quote_dto = await provider_service.refresh_quote(quote.quote_id)

            # Update quote information
            quote.quote_id = quote_dto.quote_id
            quote.apr = quote_dto.quote_terms.apr
            quote.interest_rate = quote_dto.quote_terms.interest_rate
            quote.finance_charge = quote_dto.quote_terms.finance_charge
            quote.fee = quote_dto.quote_terms.fee
            quote.due_at_signing = quote_dto.quote_terms.due_at_signing
            quote.amount_financed = quote_dto.quote_terms.amount_financed
            quote.number_of_payments = quote_dto.quote_terms.number_of_payments
            quote.payment_amount = quote_dto.quote_terms.payment_amount
            quote.first_payment_due = quote_dto.quote_terms.first_payment_due
            quote.status = "created"
            quote.quote_url = quote_dto.quote_url
            
            self.db.commit()

            return quote
        except Exception as e:
            slack_message = f"Refresh Quote: Error refreshing {quote_uid} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False
    
    def accept(self, quote_uid: str):
        pass