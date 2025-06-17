import ast
import asyncio
import time
import os
import boto3
import random
import json

from sqlalchemy.orm import aliased, contains_eager, joinedload
from sqlalchemy import func, or_, and_, update

from sqlalchemy.orm import Session
from datetime import datetime

from app.models.application.application import Application
from app.models.application.application_status import ApplicationStatus
from app.models.application.quote import Quote
from app.models.provider.provider import Provider
from app.models.provider.provider_blacklist import ProviderBlacklist
from app.models.provider.provider_intermediary import ProviderIntermediary
from app.models.application.application_payment import ApplicationPayment

from app.schemas.finance_application import FinanceApplicationDTO
from app.schemas.quote import QuoteAgreementDTO, QuoteAgreementUrlDTO, QuoteDTO, QuoteTermsDTO, QuoteDTORefresh

from app.services.providers.provider import ProviderService
from app.services.finance_application import FinanceApplicationService

from app.utils.constants import Constants
from app.utils.exceptions import BadRequestException, InternalException, NotFoundException
from app.utils.strings import generate_uid
from app.utils.slack import Slack

from app.core.log import logger


class QuoteService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, finance_application: FinanceApplicationDTO = None, endorsement_uid: str = None):
        self.db = db
        self.finance_application = finance_application
        self.endorsement_uid = endorsement_uid

    def get_quotes_by_application_id(self, application_id: str) -> list:
        application_status = (
            self.db.query(ApplicationStatus)
            .filter(
                ApplicationStatus.application_id == application_id
            )
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )
        if application_status.status == "created":
            quote_status = "selected"
        else:
            quote_status = ["accepted", "activated"]        
        
        # get quotes where first quote should be the one where endorsement_uid is None
        quotes_query = self.db.query(Quote).filter(
            Quote.application_id == application_id,
            Quote.deleted_at.is_(None)
        )

        if isinstance(quote_status, list):
            quotes_query = quotes_query.filter(Quote.status.in_(quote_status))
        else:
            quotes_query = quotes_query.filter(Quote.status == quote_status)
        
        quotes = quotes_query.order_by(Quote.created_at.asc()).all()
        
        return quotes
    
    async def create_quotes(self):
        print(f"PROVIDERS_STETSON_KEY: {os.environ.get('PROVIDERS_STETSON_KEY')}")
        print(f"PROVIDERS_STETSON_LOGIN_NAME: {os.environ.get('PROVIDERS_STETSON_LOGIN_NAME')}")
        print(f"PROVIDERS_STETSON_LOGIN_PASSWORD: {os.environ.get('PROVIDERS_STETSON_LOGIN_PASSWORD')}")
        print(f"PROVIDERS_CAPITAL_KEY: {os.environ.get('PROVIDERS_CAPITAL_KEY')}")
        print(f"PROVIDERS_CAPITAL_LOGIN_NAME: {os.environ.get('PROVIDERS_CAPITAL_LOGIN_NAME')}")
        print(f"PROVIDERS_CAPITAL_LOGIN_PASSWORD: {os.environ.get('PROVIDERS_CAPITAL_LOGIN_PASSWORD')}")
        print(f"PROVIDERS_AGILE_KEY: {os.environ.get('PROVIDERS_AGILE_KEY')}")
        print(f"PROVIDERS_AGILE_LOGIN_NAME: {os.environ.get('PROVIDERS_AGILE_LOGIN_NAME')}")
        print(f"PROVIDERS_AGILE_LOGIN_PASSWORD: {os.environ.get('PROVIDERS_AGILE_LOGIN_PASSWORD')}")
        print(f"PROVIDERS_INPUT1_USERNAME: {os.environ.get('PROVIDERS_INPUT1_USERNAME')}")
        print(f"PROVIDERS_INPUT1_PASSWORD: {os.environ.get('PROVIDERS_INPUT1_PASSWORD')}")
        print(f"PROVIDERS_INPUT1_PORTFOLIO_CODE: {os.environ.get('PROVIDERS_INPUT1_PORTFOLIO_CODE')}")
        print(f"PROVIDERS_FIRSTLINK_LOGIN_NAME: {os.environ.get('PROVIDERS_FIRSTLINK_LOGIN_NAME')}")
        print(f"PROVIDERS_FIRSTLINK_LOGIN_PASSWORD: {os.environ.get('PROVIDERS_FIRSTLINK_LOGIN_PASSWORD')}")
        print(f"PROVIDERS_FIRSTLINK_PORTFOLIO_CODE: {os.environ.get('PROVIDERS_FIRSTLINK_PORTFOLIO_CODE')}")
        print(f"DIESEL_INT_UID: {os.environ.get('DIESEL_INT_UID')}")
        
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
        
        # check if agency is on the provider's blacklist
        # if so, remove that provider from the list of providers
        # finance application object we have we have intermediary, carrier and agency uid
        record_uids_to_check = set()
        record_uids_to_check.add(self.finance_application.agency.uid)

        for policy in self.finance_application.policies:
            if policy.carrier:
                record_uids_to_check.add(policy.carrier.uid)
            if policy.intermediary:
                record_uids_to_check.add(policy.intermediary.uid)

        for provider in providers:
            provider_blacklist = self.db.query(ProviderBlacklist).filter(
                ProviderBlacklist.provider_uid == provider.provider_uid,
                ProviderBlacklist.record_uid.in_(record_uids_to_check),
                ProviderBlacklist.deleted_at.is_(None)
            ).first()

            if provider_blacklist:
                print(f"Provider {provider.provider_uid} is blacklisted for {provider_blacklist.base_table} {provider_blacklist.record_uid}")
                providers.remove(provider)

        
        firstlink = self.db.query(Provider).filter(Provider.provider_uid == Constants.PROVIDER_FIRSTLINK).first()
        if firstlink.active == 1:
            # check if intermediary on one of the policies has credentials for First in ProviderIntermediary
            # if so, only allow FirstLink in the list of providers
            # if not, remove FirstLink from the list of providers
            firstlink_provider = False
            for policy in self.finance_application.policies:
                provider_intermediary = self.db.query(ProviderIntermediary).filter(
                    ProviderIntermediary.intermediary_uid == policy.intermediary.uid,
                    ProviderIntermediary.provider_uid == Constants.PROVIDER_FIRSTLINK,
                    ProviderIntermediary.deleted_at.is_(None)
                ).first()

                if provider_intermediary and provider_intermediary.username and provider_intermediary.password:
                    firstlink_provider = True
                    break
            
            if firstlink_provider:
                providers = [provider for provider in providers if provider.short_name == "FIRSTLink"]
            else:
                providers = [provider for provider in providers if provider.short_name != "FIRSTLink"]

        print(f"Providers: {providers}")
            
        quotes = []

        if not self.endorsement_uid:
            #try:
            application = self.db.query(Application).filter(Application.id == self.finance_application.application_id).first()
            application_uid = application.application_uid
            application_alias = aliased(Application)
            if self.finance_application.replace_existing_quotes:
                # Remove existing quotes by setting deleted_at to current datetime
                self.db.execute(
                    update(Quote)
                    .where(Quote.application_id == application_alias.id)
                    .where(application_alias.application_uid == application_uid)
                    .values(deleted_at=func.now())
                    .execution_options(synchronize_session="fetch")
                )
                self.db.commit()
            else:
                # Pull latest information from existing quotes
                existing_quotes = (
                    self.db.query(Quote)
                    .join(application_alias, Quote.application_id == application_alias.id)
                    .filter(application_alias.application_uid == application_uid)
                    .filter(Quote.deleted_at.is_(None))
                    .all()
                )
                if existing_quotes:
                    tasks = [self.refresh_quote(existing_quote) for existing_quote in existing_quotes]
                    refreshed_quotes = await asyncio.gather(*tasks)
                    quotes.extend(refreshed_quotes)
                    
                # remove provider from providers
                providers = [provider for provider in self.providers if provider.uid not in [quote['provider_uid'] for quote in quotes]]

        tasks = [self.create_quote(provider) for provider in providers]
        new_quotes = await asyncio.gather(*tasks)
        quotes.extend(new_quotes)

        for quote in quotes:
            print(f"{time.time()} Quote: {quote}")
            # if quote is None, remove it from the list
            if quote is None:
                quotes.remove(quote)

        quotes = self.remove_quotes_without_fa(quotes)
        
        return self.reduce_nbr_of_quotes(quotes, 3)

        #except Exception as e:
        #    slack_message = f"Create Quotes: Error creating quotes for {self.finance_application} - {e}"
        #    self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
        #    return False

    async def create_quote(self, provider: Provider):
        # create provider service
        provider_service = ProviderService(self.db, provider=provider)

        print(f"{time.time()} Create Quote for Provider: {provider.short_name}")
        print("provider_service: ", provider_service)

        # create quote
        quote_dto = await provider_service.create_quote(self.finance_application, endorsement_uid=self.endorsement_uid)

        if hasattr(quote_dto, "quote_id") and quote_dto.quote_id != "0":
            print(f"Quote Create: {quote_dto}")
            # New quote information
            #try:
            quote_uid = generate_uid("qt")
            quote_data = {
                "quote_uid": quote_uid,
                "application_id": self.finance_application.application_id,
                "provider_uid": provider.provider_uid,
                "quote_id": quote_dto.quote_id,
                "apr": quote_dto.quote_terms.effective_apr,
                "interest_rate": quote_dto.quote_terms.interest_rate,
                "finance_charge": quote_dto.quote_terms.finance_charge,
                "fee": quote_dto.quote_terms.fee,
                "due_at_signing": quote_dto.quote_terms.due_at_signing,
                "amount_financed": quote_dto.quote_terms.amount_financed,
                "number_of_payments": quote_dto.quote_terms.number_of_payments,
                "payment_amount": quote_dto.quote_terms.payment_amount,
                "external_identifiers": quote_dto.external_identifiers,
                "status": "created",
                "endorsement_uid": self.endorsement_uid
            }
            if quote_dto.quote_url:
                quote_url = quote_dto.quote_url
            elif quote_dto.pfa_binary:
                print(f"{time.time()} Quote PFA Binary save")
                s3 = boto3.client('s3')
                bucket_name = os.environ.get('FINANCE_AGREEMENTS_BUCKET')
                object_key = f'pfa_{quote_uid}.pdf'
                print(f"{time.time()} Bucket Name: {bucket_name}")
                print(f"{time.time()} Object Key: {object_key}")

                # Upload the document to S3
                response = s3.put_object(Bucket=bucket_name, Key=object_key, Body=quote_dto.pfa_binary)
                print(f"{time.time()} Response File Upload: {response}")
                
                quote_url = f'{os.environ.get('FINANCE_AGREEMENTS_URL')}/{object_key}'
                print(f"{time.time()} Quote URL: {quote_url}")
            else:
                print(f"{time.time()} No Quote URL or PFA Binary found")
                quote_url = None

            quote_data["quote_url"] = quote_url

            if quote_dto.quote_terms.first_payment_due:
                quote_data["first_payment_due"] = quote_dto.quote_terms.first_payment_due
            else:
                quote_data["first_payment_due"] = None

            self.db.add(Quote(**quote_data))
            self.db.commit()

            quote_dto = QuoteDTO(
                uid=quote_uid,
                verified=True,
                accepted=False,
                agreements=QuoteAgreementDTO(
                    unsigned=QuoteAgreementUrlDTO(url=quote_url)
                ),
                provider=provider.provider_uid,
                provider_short_name=provider.short_name,
                quote_number=quote_dto.external_identifiers.get("QuoteNumber"),
                quote_terms=QuoteTermsDTO(
                    due_at_signing=quote_dto.quote_terms.due_at_signing,
                    amount_financed=quote_dto.quote_terms.amount_financed,
                    number_of_payments=quote_dto.quote_terms.number_of_payments,
                    payment_amount=quote_dto.quote_terms.payment_amount,
                    first_payment_due=quote_dto.quote_terms.first_payment_due,
                    effective_apr=quote_dto.quote_terms.effective_apr
                )
            )
            return quote_dto
        else:
            return None


    async def refresh(self, quote_uid: str = None):
        print(f"Refresh Quote: {quote_uid}")
        
        try:
            QuoteProvider = aliased(Provider)
            quote = self.db.query(Quote).join(
                QuoteProvider, Quote.provider_uid == QuoteProvider.provider_uid
            ).options(
                contains_eager(Quote.provider, alias=QuoteProvider)
            ).filter(
                Quote.quote_uid == quote_uid
            ).first()

            if not quote:
                raise Exception(f"Quote with UID {quote_uid} not found.")

            # Only refresh if the status is "created" or "selected"
            if quote.status not in ["created", "selected"]:
                print(f"Skipping refresh for quote {quote_uid} with status {quote.status}")
                return quote
            
            #if quote.provider.short_name == "FIRSTLink":
            #    return quote

            # create provider service
            provider_service = ProviderService(self.db, quote.provider)

            # pull latest quote information from provider
            quote_dto = await provider_service.refresh_quote(quote.quote_id)

            if quote_dto.quote_url:
                quote_url = quote_dto.quote_url
            elif quote_dto.pfa_binary:
                print(f"{time.time()} Quote PFA Binary save")
                s3 = boto3.client('s3')
                bucket_name = os.environ.get('FINANCE_AGREEMENTS_BUCKET')
                object_key = f'pfa_{quote_uid}.pdf'
                print(f"{time.time()} Bucket Name: {bucket_name}")
                print(f"{time.time()} Object Key: {object_key}")

                # Upload the document to S3
                response = s3.put_object(Bucket=bucket_name, Key=object_key, Body=quote_dto.pfa_binary)
                print(f"{time.time()} Response File Upload: {response}")
                
                quote_url = f'{os.environ.get('FINANCE_AGREEMENTS_URL')}/{object_key}'
                print(f"{time.time()} Quote URL: {quote_url}")
            else:
                print(f"{time.time()} No Quote URL or PFA Binary found")
                quote_url = None

            # Compare existing quote values with those from quote_dto
            has_changes = (
                quote.quote_id != quote_dto.quote_id or
                quote.apr != quote_dto.quote_terms.effective_apr or
                quote.interest_rate != quote_dto.quote_terms.interest_rate or
                quote.finance_charge != quote_dto.quote_terms.finance_charge or
                quote.fee != quote_dto.quote_terms.fee or
                quote.due_at_signing != quote_dto.quote_terms.due_at_signing or
                quote.amount_financed != quote_dto.quote_terms.amount_financed or
                quote.number_of_payments != quote_dto.quote_terms.number_of_payments or
                quote.payment_amount != quote_dto.quote_terms.payment_amount or
                quote.first_payment_due != quote_dto.quote_terms.first_payment_due or
                quote.quote_url != quote_url
            )
            if has_changes:
                quote.quote_id = quote_dto.quote_id
                quote.apr = quote_dto.quote_terms.effective_apr
                quote.interest_rate = quote_dto.quote_terms.interest_rate
                quote.finance_charge = quote_dto.quote_terms.finance_charge
                quote.fee = quote_dto.quote_terms.fee
                quote.due_at_signing = quote_dto.quote_terms.due_at_signing
                quote.amount_financed = quote_dto.quote_terms.amount_financed
                quote.number_of_payments = quote_dto.quote_terms.number_of_payments
                quote.payment_amount = quote_dto.quote_terms.payment_amount
                quote.first_payment_due = quote_dto.quote_terms.first_payment_due
                quote.quote_url = quote_url

                self.db.commit()
                print(f"Quote {quote_uid} updated successfully.")
            else:
                print(f"No changes detected for quote {quote_uid}. No update performed.")

            return quote
        except Exception as e:
            slack_message = f"Refresh Quote: Error refreshing {quote_uid} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False

    async def refresh_status_accepted(self, quote_uid: str, quote_id: str = None):
        """
        Refresh the status of a quote to 'accepted'.
        :param quote_uid: The unique identifier for the quote.
        :param quote_id: The ID of the quote to refresh.
        :return: QuoteDTORefresh object with updated quote information.
        :raises NotFoundException: If the quote with the given UID is not found.
        """
        logger.info("Refresh Quote", extra={"quote_uid": quote_uid, "quote_id": quote_id})

        quote = self._get_quote_with_provider(quote_uid)
        self._validate_quote_status(quote)

        provider_service = ProviderService(self.db, quote.provider)
        quote_dto = await provider_service.refresh_quote(quote_id)

        if not quote_dto:
            logger.error("No quote data returned", extra={"quote_uid": quote_uid})
            raise NotFoundException(f"Quote with ID {quote.quote_id} not found.")

        quote_url = self._get_or_generate_quote_url(quote_uid, quote_dto)

        if self._has_changes(quote, quote_dto, quote_url):
            self._apply_changes(quote, quote_dto, quote_url)
            self.db.commit()
        else:
            logger.warning("No changes detected", extra={"quote_uid": quote_uid})

        return QuoteDTORefresh(**{c.name: getattr(quote, c.name) for c in quote.__table__.columns})


    def _get_quote_with_provider(self, quote_uid: str):
        """
        Retrieve a Quote object with its associated Provider.
        :param quote_uid: The unique identifier for the quote.
        :return: The Quote object with its Provider.
        :raises Exception: If the quote with the given UID is not found.
        """
        QuoteProvider = aliased(Provider)
        quote = (
            self.db.query(Quote)
            .join(QuoteProvider, Quote.provider_uid == QuoteProvider.provider_uid)
            .options(contains_eager(Quote.provider, alias=QuoteProvider))
            .filter(Quote.quote_uid == quote_uid)
            .first()
        )
        if not quote:
            raise Exception(f"Quote with UID {quote_uid} not found.")
        return quote


    def _validate_quote_status(self, quote):
        """
        Validate that the quote status is 'accepted'.
        :param quote: The Quote object to validate.
        :raises Exception: If the quote status is not 'accepted'.
        """
        if quote.status != "accepted":
            raise Exception(f"Quote status is not 'accepted'. Current status: {quote.status}")


    def _get_or_generate_quote_url(self, quote_uid: str, quote_dto) -> str | None:
        """
        Get the quote URL from the DTO or generate it if a PFA binary is present.
        :param quote_uid: The unique identifier for the quote.
        :param quote_dto: The QuoteDTO object containing the quote data.
        :return: The quote URL if available, otherwise None.
        """
        if quote_dto.quote_url:
            return quote_dto.quote_url

        if quote_dto.pfa_binary:
            s3 = boto3.client("s3")
            bucket = os.environ["FINANCE_AGREEMENTS_BUCKET"]
            key = f"pfa_{quote_uid}.pdf"

            response = s3.put_object(Bucket=bucket, Key=key, Body=quote_dto.pfa_binary)
            logger.info("Quote PFA Binary saved", extra={"response": response})

            return f"{os.environ['FINANCE_AGREEMENTS_URL']}/{key}"

        logger.info("No Quote URL or PFA Binary found", extra={"quote_uid": quote_uid})
        return None


    def _has_changes(self, quote, dto, url) -> bool:
        """
        Check if there are changes between the existing quote and the new DTO.
        This method compares the existing quote's attributes with those in the DTO
        and the generated or existing URL.
        :param quote: The existing Quote object.
        :param dto: The QuoteDTO object containing the new values.
        :param url: The URL to compare against the existing quote's URL.
        :return: True if there are changes, False otherwise.
        """
        qt = dto.quote_terms
        return any([
            quote.quote_id != dto.quote_id,
            quote.apr != qt.effective_apr,
            quote.interest_rate != qt.interest_rate,
            quote.finance_charge != qt.finance_charge,
            quote.fee != qt.fee,
            quote.due_at_signing != qt.due_at_signing,
            quote.amount_financed != qt.amount_financed,
            quote.number_of_payments != qt.number_of_payments,
            quote.payment_amount != qt.payment_amount,
            quote.first_payment_due != qt.first_payment_due,
            quote.quote_url != url,
        ])


    def _apply_changes(self, quote, dto, url):
        """
        Apply changes from the DTO to the Quote object.
        This method updates the Quote object with the values from the DTO
        and the generated or existing URL.
        :param quote: The Quote object to update.
        :param dto: The QuoteDTO object containing the new values.
        :param url: The URL to set for the quote.
        """
        qt = dto.quote_terms
        quote.quote_id = dto.quote_id
        quote.apr = qt.effective_apr
        quote.interest_rate = qt.interest_rate
        quote.finance_charge = qt.finance_charge
        quote.fee = qt.fee
        quote.due_at_signing = qt.due_at_signing
        quote.amount_financed = qt.amount_financed
        quote.number_of_payments = qt.number_of_payments
        quote.payment_amount = qt.payment_amount
        quote.first_payment_due = qt.first_payment_due
        quote.quote_url = url


    async def accept(self, quote_uid: str, application_status: str, dp_collected: bool):
        # Retrieve Quote
        quote = self.db.query(Quote).filter(Quote.quote_uid == quote_uid).first()

        # check if application already has an accepted quote
        query = (
            self.db.query(Quote)
            .filter(
                Quote.application_id == quote.application_id,
                Quote.status == "accepted",
                Quote.deleted_at.is_(None)
            )
        )

        if quote.endorsement_uid:
            query = query.filter(Quote.endorsement_uid == quote.endorsement_uid)
        
        accepted_quote = query.first()
        if accepted_quote:
            raise BadRequestException(detail="Application already has an accepted quote")

        # Mark Quote as accepted
        if application_status == "quoteAccepted":
            quote.status = "accepted"
        elif application_status == "pendingApproval":
            quote.status = "accepted"
        self.db.commit()

        # condition to call the application payment update
        if dp_collected:
            payment_data = {
                "payment_type": "down_payment",
                "quote_uid": quote.quote_uid,
                "application_id": quote.application_id,
                "payment_method": "other",
                "payment_status": "Agency collected",
                "fees": float(0.0) if not quote.fee else quote.fee,
                "payment_amount": quote.due_at_signing
            }
            new_payment = ApplicationPayment(**payment_data)
            self.db.add(new_payment)
            self.db.commit()

        # Update Application Status to quoteAccepted
        if not quote.endorsement_uid:
            from app.services.application import ApplicationService # Circular import
            application_service = ApplicationService(self.db)
            await application_service.update_status(quote.application_id, application_status)

    def remove_quotes_without_fa(self, quotes):
        # remove quotes where the url is not a valid url
        valid_quotes = []
        for quote in quotes:
            if quote is None:
                continue
            else:
                # check if quote_url starts with http or https
                if quote.agreements.unsigned and (quote.agreements.unsigned.url.startswith("http://") or quote.agreements.unsigned.url.startswith("https://")):
                    valid_quotes.append(quote)

        return valid_quotes
    
    def reduce_nbr_of_quotes(self, quotes, max_quotes):
        print(f"{time.time()} Number of Quotes: {len(quotes)}")
        print(f"{time.time()} Max Quotes: {max_quotes}")
        
        """
        if len(quotes) > max_quotes:
            # Sort ramdomly
            random.shuffle(quotes)

            quotes = quotes[:max_quotes]
        """
            
        for quote in quotes:
            print(f"{time.time()} Quote in reduce: {quote}")
            if quote:
                self.db.query(Quote).filter(Quote.quote_uid == quote.uid).update({"status": "selected"})
                self.db.commit()


        return quotes
    
    def to_dto(self, quotes, only_accepted=False):
        quote_dtos = []

        for quote in quotes:
            print(f"Quote status: {quote.status}")
            if only_accepted and (quote.status != "accepted" and quote.status != "activated"):
                continue
            else:
                external_identifiers = ast.literal_eval(quote.external_identifiers)
                print(f"quote_url: {quote.quote_url}")
                if not quote.quote_url is None:
                    quote_dto = QuoteDTO(
                        uid=quote.quote_uid,
                        endorsement_uid=quote.endorsement_uid,
                        status=quote.status,
                        verified=quote.verified,
                        agreements=QuoteAgreementDTO(
                            unsigned=QuoteAgreementUrlDTO(url=quote.quote_url)
                        ),
                        provider=quote.provider_uid,
                        provider_short_name=quote.provider.short_name,
                        provider_name=quote.provider.name,
                        quote_id=quote.quote_id,
                        quote_number=external_identifiers.get("QuoteNumber"),
                        account_number=external_identifiers.get("AccountNumber", None),
                        quote_terms=QuoteTermsDTO(
                            due_at_signing=quote.due_at_signing,
                            amount_financed=quote.amount_financed,
                            number_of_payments=quote.number_of_payments,
                            payment_amount=quote.payment_amount,
                            first_payment_due=quote.first_payment_due.strftime("%Y-%m-%d") if quote.first_payment_due else None,
                            effective_apr=quote.apr
                        )
                    )
                    quote_dtos.append(quote_dto)
        
        return quote_dtos

    def delete_existing_quote(self, application_uid: str, provider_short_name: str):
        provider = self.db.query(Provider).filter(Provider.short_name == provider_short_name).first()

        if not provider:
            raise Exception(f"No provider found with short name {provider_short_name}")

        application = (
            self.db.query(Application)
            .filter(Application.application_uid == application_uid, Application.deleted_at.is_(None))
            .options(
                joinedload(Application.application_statuses),
            )
            .order_by(Application.version_id.desc())
            .first()
        )

        if not application:
            raise Exception(f"No application found with UID {application_uid}")

        quote = self.db.query(Quote).filter(
            Quote.application_id == application.id,  
            Quote.provider_uid == provider.provider_uid,  
            Quote.deleted_at.is_(None)  
        ).first()

        if not quote:
            print(f"No existing quote found for provider {provider_short_name} in application {application_uid}")
            return

        quote.deleted_at = func.now()
        self.db.commit()

        print(f"Deleted quote with UID {quote.quote_uid} for provider {provider_short_name} in application {application_uid}")


    async def create_new_quote_for_provider(self, application_id: str, provider_short_name: str):
        provider = self.db.query(Provider).filter(Provider.short_name == provider_short_name).first()

        if not provider:
            raise NotFoundException(f"Provider with short name {provider_short_name} not found.")

        application = (
            self.db.query(Application)
            .filter(Application.application_uid == application_uid, Application.deleted_at.is_(None))
            .options(
                joinedload(Application.application_statuses),
            )
            .order_by(Application.version_id.desc())
            .first()
        )

        if not application:
            raise NotFoundException(f"Application with ID {application_id} not found.")

        existing_quotes = self.db.query(Quote).filter(
            Quote.application_id == application.id,
            Quote.deleted_at.is_(None)
        ).all()

        current_quote = next((q for q in existing_quotes if q.provider_uid == provider.provider_uid), None)

        if current_quote:
            print(f"Existing quote found for provider {provider_short_name} with status {current_quote.status}")
            current_quote_status = current_quote.status

            finance_application_service = FinanceApplicationService(self.db, application.id)
            finance_application = finance_application_service.create()

            if not finance_application:
                raise Exception(f"No Finance Application found for application ID: {application_id}")

            quote_service = QuoteService(self.db, finance_application=finance_application)
            new_quote = await quote_service.create_quote(provider)

            if new_quote:
                self.db.query(Quote).filter(Quote.quote_uid == new_quote.uid).update({"status": current_quote_status})
                self.db.commit()
                print(f"New quote created for provider {provider_short_name} with status matching existing quote")
                return new_quote
            else:
                raise Exception(f"Failed to create new quote for provider {provider_short_name}")

        else:
            selected_quotes_count = sum(1 for q in existing_quotes if q.status == 'selected')

            if selected_quotes_count >= 3:
                new_quote_status = 'created'
            else:
                new_quote_status = 'selected'

            finance_application_service = FinanceApplicationService(self.db, application.id)
            finance_application = finance_application_service.create()

            if not finance_application:
                raise Exception(f"No Finance Application found for application ID: {application_id}")

            quote_service = QuoteService(self.db, finance_application=finance_application)
            new_quote = await quote_service.create_quote(provider)

            if new_quote:
                self.db.query(Quote).filter(Quote.quote_uid == new_quote.uid).update({"status": new_quote_status})
                self.db.commit()
                print(f"New quote created for provider {provider_short_name} with status {new_quote_status}")
                return new_quote
            else:
                raise Exception(f"Failed to create new quote for provider {provider_short_name}")

    async def refresh_provider_quote(self, application_id: str, provider_short_name: str):
        self.delete_existing_quote(application_id, provider_short_name)
        new_quote = await self.create_new_quote_for_provider(application_id, provider_short_name)

        return new_quote
    
    async def process(self, quote_uid: str):
        QuoteProvider = aliased(Provider)
        quote = self.db.query(Quote).join(
            QuoteProvider, Quote.provider_uid == QuoteProvider.provider_uid
        ).options(
            contains_eager(Quote.provider, alias=QuoteProvider)
        ).filter(
            Quote.quote_uid == quote_uid
        ).first()

        if not quote:
            raise Exception(f"Quote with UID {quote_uid} not found.")

        provider_service = ProviderService(self.db, quote.provider)
        down_payment_sum = sum(payment.payment_amount for payment in quote.application.application_payments if payment.payment_type == 'down_payment')
        
        print(f"Down Payment Sum: {down_payment_sum}")
        print(f"Quote Provider: {quote.provider.short_name}")
        print(f"Quote Due at Signing: {quote.due_at_signing}")
        if quote.provider.short_name == 'FIRSTLink':
            dp_amount = quote.due_at_signing
        else:
            dp_amount = 0
        
        process_quote = await provider_service.process_quote(quote.quote_id, dp_amount)
        if process_quote['IsSuccessful'] == True:
            processed_time = datetime.now().strftime("%d/%m/%Y %H:%M")

            if quote.status_details is None:
                quote.status_details = json.dumps({"processed_time": processed_time})
            else:
                status_details = json.loads(quote.status_details)
                status_details["processed_time"] = processed_time
                quote.status_details = json.dumps(status_details)
            
            self.db.commit()

        if quote.provider.short_name == 'FIRSTLink':
            # update application status to pendingApproval
            from app.services.application import ApplicationService
            application_service = ApplicationService(self.db)
            await application_service.update_status(quote.application_id, 'pendingApproval')

        return process_quote


    async def quote_specific_finance_provider(self, application_uid: str, provider_uid: str,):
        # Find the application
        application = self.db.query(Application).filter(
            Application.application_uid == application_uid
        ).first()
        
        if not application:
            raise NotFoundException(f"Application with UID {application_uid} not found")
        
        # Find the provider
        provider_query = self.db.query(Provider).filter(Provider.active == True)
        provider = provider_query.filter(Provider.provider_uid == provider_uid).first()
        
        if not provider:
            raise NotFoundException("Provider not found or inactive")
        
        # Check if provider is blacklisted for the agency
        provider_blacklist = self.db.query(ProviderBlacklist).filter(
                ProviderBlacklist.provider_uid == provider.provider_uid,
                ProviderBlacklist.agency_uid == application.agency_uid,
                ProviderBlacklist.deleted_at.is_(None)
        ).first()

        if provider_blacklist:
            raise BadRequestException(f"Provider {provider.provider_uid} is blacklisted for agency {provider_blacklist.agency_uid}")
        
        # Get existing quotes
        existing_quotes = self.db.query(Quote).filter(
            Quote.application_id == application.id,
            Quote.deleted_at.is_(None),
            Quote.status == "selected"
        ).all()

        
        # Check if one of the existing quotes is from the same provider
        existing_provider_quote = next(
            (q for q in existing_quotes if q.provider_uid == provider.provider_uid), 
            None
        )

        if existing_provider_quote:
            # Replace the existing quote
            existing_provider_quote.deleted_at = func.now()
            self.db.commit()
        

        # Create Finance Application Object
        fa_service = FinanceApplicationService(self.db, application.id)
        finance_application = fa_service.create()
        self.finance_application = finance_application
        # Create new quote
        new_quote = await self.create_quote(provider)
        print("new_quote", new_quote)
        
        if not new_quote:
            raise InternalException("Failed to create new quote")
        
        # Update the status to "selected"
        self.db.query(Quote).filter(Quote.quote_uid == new_quote.uid).update({"status": "selected"})
        self.db.commit()
        
        return new_quote
