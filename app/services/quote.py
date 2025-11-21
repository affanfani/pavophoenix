import ast
import asyncio
import os
import boto3
import random
import json
import uuid
import base64
from io import BytesIO
from urllib.parse import urlparse
from datetime import datetime, timezone
from fastapi.encoders import jsonable_encoder

from sqlalchemy.orm import aliased, contains_eager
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
from app.schemas.quote import QuoteAgreementDTO, QuoteAgreementUrlDTO, QuoteDTO, QuoteTermsDTO, QuoteDTORefresh, UpdateQuoteDTO

from app.services.providers.provider import ProviderService
from app.services.finance_application import FinanceApplicationService
from app.repository.quote_repository import QuoteRepository

from app.utils.constants import Constants
from app.utils.exceptions import BadRequestException, GeneralException, InternalException, NotFoundException
from app.utils.strings import generate_uid
from app.utils.slack import Slack
from app.constants import constants

from app.core.log import logger

class QuoteService:
    
    slack_util = Slack()
    
    def __init__(self, db: Session, finance_application: FinanceApplicationDTO = None, endorsement_uid: str = None):
        self.db = db
        self.finance_application = finance_application
        self.endorsement_uid = endorsement_uid
        self.quote_repo = QuoteRepository(db)

    def get_quotes_by_application_id(self, application_id: str) -> list:
        """
        Retrieves quotes for a given application ID. The first quote returned should be the one where endorsement_uid is None.

        When no quote has been accepted by the Agent yet (application status "created"), we only return quotes with status "selected".
        In other cases, we return quotes with status "accepted" or "activated".

        The quotes are ordered by creation date in ascending order, so the first quote in the list is the one with the earliest creation date.
        That means as soon as the original quote has been accepted by the Agent, it will always be the first quote in the list.

        Args:
            application_id (str): The ID of the application for which to retrieve quotes.

        Returns:
            list: A list of Quote objects associated with the specified application ID, ordered by creation date.
        
        Raises:
            None.
        """
        
        application_status = (
            self.db.query(ApplicationStatus)
            .filter(
                ApplicationStatus.application_id == application_id
            )
            .order_by(ApplicationStatus.created_at.desc())
            .first()
        )    
        
        # get quotes where first quote should be the one where endorsement_uid is None
        quotes_query = self.db.query(Quote).filter(
            Quote.application_id == application_id,
            Quote.deleted_at.is_(None)
        )

        if application_status.status == "created":
            quote_status = "selected"
            quotes_query = quotes_query.filter(Quote.status == quote_status) 
        else:
            quote_status = ["accepted", "activated"]   
            quotes_query = quotes_query.filter(Quote.status.in_(quote_status))    
        
        quotes = quotes_query.order_by(Quote.created_at.asc()).all()
        
        return quotes
    
    async def create_quotes(self):
        """
        Creates quotes for the finance application. 
        This method retrieves all active providers, 
        checks if agency, carrier or intermediary is blacklisted by any provider, 
        and then creates quotes for each provider that is not blacklisted.

        If the finance application has existing quotes and the replace_existing_quotes flag is set to True,
        it will remove existing quotes by setting their deleted_at field to the current datetime.

        Args:
            None.

        Returns:
            list: A list of QuoteDTO objects representing the created quotes.
        
        Raises:
            None.
        """
        
        batch_id = str(uuid.uuid4())[:8]
        
        logger.info(
            f"[QUOTE-BATCH-{batch_id}] START create_quotes",
            extra={
                "batch_id": batch_id,
                "application_id": self.finance_application.application_id if self.finance_application else None,
                "timestamp": datetime.now().isoformat()
            }
        )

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
        
        # Check the providder blacklist for the agency, carrier and intermediary
        # And remove providers from the list if any of them is blacklisted
        record_uids_to_check = set()
        record_uids_to_check.add(self.finance_application.agency.uid)


        for policy in self.finance_application.policies:
            if policy.carrier:
                record_uids_to_check.add(policy.carrier.uid)
            if policy.intermediary:
                record_uids_to_check.add(policy.intermediary.uid)

        logger.info(f"Record UIDs to check for blacklist create quote", extra={"record_uids_to_check": list(record_uids_to_check), "providers":providers, "application_uid": self.finance_application.application_id})

        for provider in providers:
            provider_blacklist = self.db.query(ProviderBlacklist).filter(
                ProviderBlacklist.provider_uid == provider.provider_uid,
                ProviderBlacklist.record_uid.in_(record_uids_to_check),
                ProviderBlacklist.deleted_at.is_(None)
            ).first()

            logger.info("Checking provider blacklist", extra={"provider_uid": provider.provider_uid, "record_uids_to_check": list(record_uids_to_check), "provider_blacklist": provider_blacklist})

            if provider_blacklist:
                logger.info(f"Provider {provider.provider_uid} is blacklisted for {provider_blacklist.base_table} {provider_blacklist.record_uid}")
                providers.remove(provider)

        
        # If FIRSTlink is active, we need to do some checks because FIRST insurance does not want to be listed together with other providers.
        # So, we check if the intermediary on one of the policies has credentials for First in ProviderIntermediary
        # If so, only allow FirstLink in the list of providers
        # If not, remove FirstLink from the list of providers
        # That way we have, or only a quote for FIRST, or no quote for FIRSTLink at all.
        firstlink = self.db.query(Provider).filter(Provider.provider_uid == Constants.PROVIDER_FIRSTLINK).first()
        if firstlink.active == 1:
            firstlink_provider = False
            for policy in self.finance_application.policies:
                provider_intermediary = self.db.query(ProviderIntermediary).filter(
                    ProviderIntermediary.intermediary_uid == policy.intermediary.uid,
                    ProviderIntermediary.provider_uid == Constants.PROVIDER_FIRSTLINK,
                    ProviderIntermediary.deleted_at.is_(None)
                ).first()
                
                if provider_intermediary is not None:
                    provider_intermediary_dict = {column.name: getattr(provider_intermediary, column.name) for column in provider_intermediary.__table__.columns}
                    logger.info(
                        "Provider Intermediary found",
                        extra={"provider_intermediary": provider_intermediary_dict}
                    )
                else:
                    logger.info(
                        f"No ProviderIntermediary found for policy {policy.uid} and provider FIRSTLink"
                    )
        
                if provider_intermediary and provider_intermediary.username and provider_intermediary.password:
                    firstlink_provider = True
                    break
            
            if firstlink_provider:
                providers = [provider for provider in providers if provider.short_name == "FIRSTLink"]
            else:
                providers = [provider for provider in providers if provider.short_name != "FIRSTLink"]

        logger.info(
            f"[QUOTE-BATCH-{batch_id}] Providers after filtering: {len(providers)} active providers",
            extra={
                "batch_id": batch_id,
                "providers": [p.short_name for p in providers],
                "timestamp": datetime.now().isoformat()
            }
        )
            
        quotes = []

        try:
            
            if not self.endorsement_uid:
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
                        
                    # Remove provider from providers.
                    # This is to ensure that we do not create a new quote for a provider that already has a quote
                    providers = [provider for provider in self.providers if provider.uid not in [quote['provider_uid'] for quote in quotes]]

            # Before asyncio.gather
            logger.info(
                f"[QUOTE-BATCH-{batch_id}] PRE-CONCURRENT - Creating quotes for {len(providers)} providers",
                extra={
                    "batch_id": batch_id,
                    "providers": [p.short_name for p in providers],
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            # Create quotes for each provider still in the list
            if firstlink_provider:
                tasks = [
                   # self.create_quote(provider, 15, 9),
                    self.create_quote(provider, 20, 10)
                ]
            else:
                tasks = [self.create_quote(provider) for provider in providers]

            new_quotes = await asyncio.gather(*tasks)
            quotes.extend(new_quotes)
            
            # After asyncio.gather
            logger.info(
                f"[QUOTE-BATCH-{batch_id}] POST-CONCURRENT - Quotes created",
                extra={
                    "batch_id": batch_id,
                    "quotes_created": len([q for q in new_quotes if q]),
                    "timestamp": datetime.now().isoformat()
                }
            )

            for quote in quotes:
                # if quote is None, remove it from the list
                # this means that the quote was not created successfully
                if quote is None:
                    quotes.remove(quote)

            quotes = self.remove_quotes_without_fa(quotes)
            
            final_quotes = self.reduce_nbr_of_quotes(quotes, None) # we are currently not limiting the number of quotes, so we pass None
            
            logger.info(
                f"[QUOTE-BATCH-{batch_id}] COMPLETE create_quotes",
                extra={
                    "batch_id": batch_id,
                    "application_id": self.finance_application.application_id,
                    "quotes_count": len(final_quotes) if final_quotes else 0,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            return final_quotes

        except Exception as e:
            logger.error(
                f"[QUOTE-BATCH-{batch_id}] ERROR create_quotes",
                extra={
                    "batch_id": batch_id,
                    "application_id": self.finance_application.application_id if self.finance_application else None,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            slack_message = f"Create Quotes: Error creating quotes for {self.finance_application} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            
            return []

    async def create_quote(self, provider: Provider, down_payment_perc: int = 20,monthly_installments: int = 10):
        """
        Creates a quote for a given provider.

        Args:
            provider (Provider): The provider for which to create the quote.

        Returns:
            QuoteDTO: A QuoteDTO object containing the details of the created quote, or None if the quote could not be created.
        
        Raises:
            None.
        """
        
        # create provider service
        provider_service = ProviderService(self.db, provider=provider)
    
        logger.info(f"Create Quote for Provider: {provider.short_name}")
        
        # create quote through the service for the provider    
        try:
            quote_dto = await provider_service.create_quote(self.finance_application, endorsement_uid=self.endorsement_uid, down_payment_perc = down_payment_perc, monthly_installments = monthly_installments)
            
            if not quote_dto or not hasattr(quote_dto, "quote_id") or quote_dto.quote_id == "0":
                logger.warning(f"No quote returned for provider {provider.short_name}, skipping DB persist")
                return None            
            
        except Exception as e:
            logger.exception(f"[DEBUG] Error inside provider_service.create_quote: {e}")
            raise    
        if hasattr(quote_dto, "quote_id") and quote_dto.quote_id != "0":
            # New quote information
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

            quote_url = self.process_quote_url(quote_dto,quote_uid)

            quote_data["quote_url"] = quote_url

            if quote_dto.quote_terms.first_payment_due:
                quote_data["first_payment_due"] = quote_dto.quote_terms.first_payment_due
            else:
                quote_data["first_payment_due"] = None

            logger.info(
                "[DEBUG] QUOTE_DATA before DB.add",
                extra={"quote_data": quote_data}
            )
            
            if quote_data is None:
                logger.warning(f"quote_data is None to {provider.short_name}, will not be added to the DB")
            else:
                logger.info(f"Persisting quote_data for {provider.short_name}", extra={"quote_data": quote_data})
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
        """
        Pulls the latest quote details for the given quote uid.

        Args:
            quote_uid (str): The unique identifier of the quote to refresh.

        Returns:
            Quote: The updated Quote object with the latest details from the provider.

        Raises:
            Exception: If the quote with the given UID is not found or if there is an error during the refresh process.
        """
        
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
                raise GeneralException(f"Quote with UID {quote_uid} not found.")

            # Only refresh if the status is "created" or "selected"
            if quote.status not in ["created", "selected"]:
                logger.info(f"Skipping refresh for quote {quote_uid} with status {quote.status}")
                return quote
            
            #if quote.provider.short_name == "FIRSTLink":
            #    return quote

            # create provider service
            provider_service = ProviderService(self.db, quote.provider)

            # pull latest quote information from provider
            quote_dto = await provider_service.refresh_quote(quote.quote_id)

            quote_url = self.process_quote_url(quote_dto,quote_uid)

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
                logger.info("Quote url refreshed", extra={"quote_uid": quote_uid, "quote_url": quote_url})
                logger.info(f"Quote {quote_uid} updated with new details from provider {quote.provider.short_name}")

            return quote
        
        except Exception as e:
            slack_message = f"Refresh Quote: Error refreshing {quote_uid} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            return False

    def process_quote_url(self, quote: QuoteDTO, quote_uid: str = None):
        """
        Processes the quote URL for a given quote.
        
        If the quote URL is not None, it returns the URL.
        If the quote URL is None, it checks if the quote has a PFA binary and uploads it to S3.
        If the upload is successful, it returns the S3 URL.
        If neither is available, it returns None.

        Args:
            quote (Quote): The Quote object containing the quote details.

        Returns:
            str: The processed quote URL or None if no valid URL is available.

        Raises:
            None.
        """
        logger.info(f"Processing quote URL for quote", extra={"quote": quote})
        
        if quote.quote_url:
            return quote.quote_url
        elif quote.pfa_binary:
            s3 = boto3.client('s3')
            bucket_name = os.environ.get('FINANCE_AGREEMENTS_BUCKET')
            object_key = f'pfa_{quote_uid}.pdf'
            logger.info(f"object_key", extra={"object_key": object_key})
            
            # Upload the document to S3
            s3.put_object(Bucket=bucket_name, Key=object_key, Body=quote.pfa_binary, ContentDisposition='inline', ContentType= 'application/pdf' )
            
            return f'{os.environ.get("FINANCE_AGREEMENTS_URL")}/{object_key}'
        
        return None
    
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
        """
        Accepts a quote and updates the application status accordingly.

        Args:
            quote_uid (str): The unique identifier of the quote to accept.
            application_status (str): The new status to set for the application after accepting the quote.
            dp_collected (bool): Indicates whether the down payment has been collected.

        Returns:
            Quote: The updated Quote object with the latest details from the provider.

        Raises:
            Exception: If the quote with the given UID is not found or if there is an error during the refresh process.
        """
        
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
        quote.status = "accepted"
        self.db.commit()


        # If dp_collected is True, we will add a payment record for the down payment,
        # as the Agent has indicated they already collected the down payment.
        if dp_collected:
            if quote.endorsement_uid:
                payment_data = {
                    "payment_type": "down_payment",
                    "quote_uid": quote.quote_uid,
                    "application_id": quote.application_id,
                    "payment_method": "other",
                    "payment_status": "Agency collected",
                    "fees": float(0.0) if not quote.fee else quote.fee,
                    "payment_amount": quote.due_at_signing,
                    "endorsement_uid": quote.endorsement_uid
                }
            else:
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
        # This should only be done if the quote is not an endorsement quote,
        # Since accepting an endorsement quote does not change the application status
        if not quote.endorsement_uid:
            application = self.db.query(Application).filter(
                Application.id == quote.application_id
            ).first()

            from app.services.application import ApplicationService # Circular import
            application_service = ApplicationService(self.db)
            await application_service.update_status(application.application_uid, application_status)

    def remove_quotes_without_fa(self, quotes):
        """
        Removes quotes that do not have a valid URL or agreements from the list of quotes.

        Args:
            quotes (list): A list of Quote objects to filter.

        Returns:
            list: A filtered list of Quote objects that have valid URLs and agreements.

        Raises:
            None.
        """
        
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
    
    def reduce_nbr_of_quotes(self, quotes, max_quotes=None):
        """
        Reduces the number of quotes to a maximum specified by max_quotes.

        Args:
            quotes (list): A list of Quote objects to filter.
            max_quotes (int): The maximum number of quotes to return.

        Returns:
            list: A filtered list of Quote objects, limited to the specified maximum number.

        Raises:
            None.
        """
        
        if max_quotes is None:
            logger.info("No max_quotes specified, returning all quotes")
        else:
            logger.info(f"Reducing number of quotes from {len(quotes)} to {max_quotes}")
            if len(quotes) > max_quotes:
                # Sort ramdomly
                random.shuffle(quotes)
                quotes = quotes[:max_quotes]
                    
        for quote in quotes:
            if quote:
                self.db.query(Quote).filter(Quote.quote_uid == quote.uid).update({"status": "selected"})
                self.db.commit()

        return quotes
    
    def to_dto(self, quotes, only_accepted=False):
        quote_dtos = []

        for quote in quotes:
            if only_accepted and (quote.status != "accepted" and quote.status != "activated"):
                continue
            else:
                external_identifiers = ast.literal_eval(quote.external_identifiers)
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

    async def renew_provider_quote(self, application_uid: str, provider_short_name: str):
        """
        Generates a new quote for the specified provider and application.
        This method first deletes any existing quote for the provider in the application,
        then creates a new quote using the provider's service.

        This does NOT create a new version of the application.

        Args:
            application_uid (str): The unique identifier of the application for which to create the quote.
            provider_short_name (str): The short name of the provider for which to create the quote.

        Returns:
            QuoteDTO: A QuoteDTO object containing the details of the newly created quote.

        Raises:
            None.
        """

        try:
            self.delete_existing_quote(application_uid, provider_short_name)
            new_quote = await self.create_new_quote_for_provider(application_uid, provider_short_name)
        except Exception as e:
            logger.error(f"Error renewing quote for provider {provider_short_name} in application {application_uid}: {e}")
            return None

        return new_quote
    
    def delete_existing_quote(self, application_uid: str, provider_short_name: str):
        """
        Deletes an existing quote for the specified provider and application.

        Args:
            application_uid (str): The unique identifier of the application for which to create the quote.
            provider_short_name (str): The short name of the provider for which to create the quote.

        Returns:
            None.

        Raises:
            None.
        """

        provider = self.db.query(Provider).filter(Provider.short_name == provider_short_name).first()

        if not provider:
            raise GeneralException(f"No provider found with short name {provider_short_name}")

        application = self.db.query(Application).filter(
            Application.application_uid == application_uid
        ).first()

        if not application:
            raise GeneralException(f"No application found with UID {application_uid}")

        quote = self.db.query(Quote).filter(
            Quote.application_id == application.id,  
            Quote.provider_uid == provider.provider_uid,  
            Quote.deleted_at.is_(None)  
        ).first()

        if not quote:
            logger.info(f"No existing quote found for provider {provider_short_name} in application {application_uid}")
            return

        quote.deleted_at = func.now()
        self.db.commit()

        logger.info(f"Deleted quote with UID {quote.quote_uid} for provider {provider_short_name} in application {application_uid}")

    async def create_new_quote_for_provider(self, application_uid: str, provider_short_name: str):
        """
        Creates a quote for a given provider and application.

        Args:
            application_uid (str): The unique identifier of the application for which to create the quote.
            provider_short_name (str): The short name of the provider for which to create the quote.

        Returns:
            QuoteDTO: A QuoteDTO object containing the details of the newly created quote.
        
        Raises:
            NotFoundException: If the provider or application is not found.
            GeneralException: If there is an error creating the quote.
        """
        
        provider = self.db.query(Provider).filter(Provider.short_name == provider_short_name).first()

        if not provider:
            raise NotFoundException(f"Provider with short name {provider_short_name} not found.")

        application = self.db.query(Application).filter(Application.application_uid == application_uid).first()

        if not application:
            raise NotFoundException(f"Application with UID {application_uid} not found.")

        existing_quotes = self.db.query(Quote).filter(
            Quote.application_id == application.id,
            Quote.deleted_at.is_(None)
        ).all()

        current_quote = next((q for q in existing_quotes if q.provider_uid == provider.provider_uid), None)

        if current_quote:
            logger.debug(f"Existing quote found for provider {provider_short_name} with UID {current_quote.quote_uid}")
            new_quote_status = current_quote.status
        else:
            new_quote_status = 'selected'

        finance_application_service = FinanceApplicationService(self.db, application.id)
        finance_application = finance_application_service.create()

        if not finance_application:
            raise GeneralException(f"No Finance Application found for application UID: {application_uid}")

        quote_service = QuoteService(self.db, finance_application=finance_application)
        new_quote = await quote_service.create_quote(provider)

        if new_quote:
            self.db.query(Quote).filter(Quote.quote_uid == new_quote.uid).update({"status": new_quote_status})
            self.db.commit()
            logger.info(f"New quote created for provider {provider_short_name} with UID {new_quote.uid} and status {new_quote_status}")
            return new_quote
        else:
            raise GeneralException(f"Failed to create new quote for provider {provider_short_name}")
    
    async def process(self, quote_uid: str):
        """
        Processes the quote for the given quote UID using the provider service.
        This will send a processing request to the provider to initiate the activation of the quote.

        Args:
            quote_uid (str): The unique identifier of the quote to process.

        Returns:
            dict: The response after processing the quote, which may include details such as the processing status and any relevant information from the provider.

        Raises:
            None.
        """
        
        QuoteProvider = aliased(Provider)
        quote = self.db.query(Quote).join(
            QuoteProvider, Quote.provider_uid == QuoteProvider.provider_uid
        ).options(
            contains_eager(Quote.provider, alias=QuoteProvider)
        ).filter(
            Quote.quote_uid == quote_uid
        ).first()

        if not quote:
            logger.error(f"Quote with UID {quote_uid} not found.")
            slack_message = f"Process Quote: Quote with UID {quote_uid} not found."
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))

            return None

        process_payment = 0.0
        application_payment = self.db.query(ApplicationPayment).filter(
            ApplicationPayment.quote_uid == quote_uid,
            ApplicationPayment.payment_type == 'down_payment',
            ApplicationPayment.payment_status == 'Agency collected',
        ).first()

        if application_payment:
            process_payment = quote.due_at_signing

        provider_service = ProviderService(self.db, quote.provider)
        process_quote = await provider_service.process_quote(quote.quote_id, process_payment)
        
        if process_quote['IsSuccessful'] == True:
            processed_time = datetime.now().strftime("%d/%m/%Y %H:%M")

            if quote.status_details is None:
                quote.status_details = json.dumps({"processed_time": processed_time})
            else:
                status_details = json.loads(quote.status_details)
                status_details["processed_time"] = processed_time
                quote.status_details = json.dumps(status_details)
            
            self.db.commit()
        
            application = self.db.query(Application).filter(
                Application.id == quote.application_id
            ).first()
            
            # update application status to pendingApproval
            from app.services.application import ApplicationService
            application_service = ApplicationService(self.db)
            await application_service.update_status(application.application_uid, 'pendingApproval')

        return process_quote



    async def create_quotes_for_specific_provider(self, firstlink_provider: bool) :
        """
        Creates quotes for the finance application. 
        This method retrieves all active providers, 
        checks if agency, carrier or intermediary is blacklisted by any provider, 
        and then creates quotes for each provider that is not blacklisted.

        If the finance application has existing quotes and the replace_existing_quotes flag is set to True,
        it will remove existing quotes by setting their deleted_at field to the current datetime.

        Args:
            None.

        Returns:
            list: A list of QuoteDTO objects representing the created quotes.
        
        Raises:
            None.
        """
        
        batch_id = str(uuid.uuid4())[:8]
        
        logger.info(
            "Create quote for a specific provider for requote",
            extra={
                "batch_id": batch_id,
                "application_id": self.finance_application.application_id if self.finance_application else None,
                "timestamp": datetime.now().isoformat(),
                "firstlink_provider": firstlink_provider
            }
        )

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
        
        # Check the providder blacklist for the agency, carrier and intermediary
        # And remove providers from the list if any of them is blacklisted
        record_uids_to_check = set()
        record_uids_to_check.add(self.finance_application.agency.uid)

        for policy in self.finance_application.policies:
            if policy.carrier:
                record_uids_to_check.add(policy.carrier.uid)
            if policy.intermediary:
                record_uids_to_check.add(policy.intermediary.uid)

        logger.info(f"Record UIDs to check for blacklist", extra={"record_uids_to_check": list(record_uids_to_check), "providers":providers, "application_uid": self.finance_application.application_id})

        for provider in providers:
            provider_blacklist = self.db.query(ProviderBlacklist).filter(
                ProviderBlacklist.provider_uid == provider.provider_uid,
                ProviderBlacklist.record_uid.in_(record_uids_to_check),
                ProviderBlacklist.deleted_at.is_(None)
            ).first()

            logger.info(f"Checking blacklist", extra={"provider_blacklist": provider_blacklist, "provider_uid": provider.provider_uid, "record_uids_to_check": list(record_uids_to_check)})

            if provider_blacklist:
                logger.info(f"Provider {provider.provider_uid} is blacklisted for {provider_blacklist.base_table} {provider_blacklist.record_uid}")
                providers.remove(provider)

        

        if firstlink_provider:
            providers = [provider for provider in providers if provider.short_name == "FIRSTLink"]
        else:
            providers = [provider for provider in providers if provider.short_name != "FIRSTLink"]

        logger.info(
            f"[QUOTE-BATCH-{batch_id}] Providers after filtering: {len(providers)} active providers",
            extra={
                "batch_id": batch_id,
                "providers": [p.short_name for p in providers],
                "timestamp": datetime.now().isoformat()
            }
        )
            
        quotes = []

        try:
            
            if not self.endorsement_uid:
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
                        
                    # Remove provider from providers.
                    # This is to ensure that we do not create a new quote for a provider that already has a quote
                    providers = [provider for provider in self.providers if provider.uid not in [quote['provider_uid'] for quote in quotes]]

            # Before asyncio.gather
            logger.info(
                f"[QUOTE-BATCH-{batch_id}] PRE-CONCURRENT - Creating quotes for {len(providers)} providers",
                extra={
                    "batch_id": batch_id,
                    "providers": [p.short_name for p in providers],
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            # Create quotes for each provider still in the list
            if firstlink_provider:
                tasks = [
                    self.create_quote(provider, 15, 9),
                    self.create_quote(provider, 20, 10)
                ]
            else:
                tasks = [self.create_quote(provider) for provider in providers]

            new_quotes = await asyncio.gather(*tasks)
            quotes.extend(new_quotes)
            
            # After asyncio.gather
            logger.info(
                f"[QUOTE-BATCH-{batch_id}] POST-CONCURRENT - Quotes created",
                extra={
                    "batch_id": batch_id,
                    "quotes_created": len([q for q in new_quotes if q]),
                    "timestamp": datetime.now().isoformat()
                }
            )

            for quote in quotes:
                # if quote is None, remove it from the list
                # this means that the quote was not created successfully
                if quote is None:
                    quotes.remove(quote)

            quotes = self.remove_quotes_without_fa(quotes)
            
            final_quotes = self.reduce_nbr_of_quotes(quotes, None) # we are currently not limiting the number of quotes, so we pass None
            
            logger.info(
                f"COMPLETE create_quotes_for_specific_provider",
                extra={
                    "batch_id": batch_id,
                    "application_id": self.finance_application.application_id,
                    "quotes_count": len(final_quotes) if final_quotes else 0,
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            return final_quotes

        except Exception as e:
            logger.error(
                f"ERROR creating quote for specific provider",
                extra={
                    "batch_id": batch_id,
                    "application_id": self.finance_application.application_id if self.finance_application else None,
                    "error": str(e),
                    "timestamp": datetime.now().isoformat()
                }
            )
            
            slack_message = f"Create Quotes: Error creating quotes for {self.finance_application} - {e}"
            self.slack_util.send_message(slack_message, os.environ.get("SLACK_ERROR_CHANNEL"))
            
            return []
        
    async def admin_update_quote(self, quote_uid, request: UpdateQuoteDTO):
        """
        Updates an existing quote record in the system, optionally uploading a new file 
        and generating a new quote URL if a Base64-encoded file is provided.

        This function handles the main business logic for updating a quote:
        - Logs the request details for auditing.
        - Decodes and uploads a Base64 file if present.
        - Calls the repository method to update the quote record.
        - Returns the updated quote as a JSON-serializable object.

        Args:
            quote_uid (str): 
                The unique identifier (UUID) of the quote to be updated.
            request (UpdateQuoteDTO): 
                The data transfer object containing the quote fields to update. 
                It may include fields such as quote_number, amount_financed, 
                apr, finance_charge, due_at_signing, and an optional 
                Base64-encoded file (`upload_file_base64`).

        Raises:
            ValueError: 
                - If the Base64 file decoding or upload fails.  
                - If no quote is found matching the given `quote_uid`.

        Returns:
            dict: 
                A JSON-serializable dictionary representing the updated quote, 
                including any new file URL if a document was uploaded.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_SERVICE,
            extra={
                "quote_uid": quote_uid,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        )
        
        new_quote_url = None
        
        if request.upload_file_base64:
            try:
                decoded_file = base64.b64decode(request.upload_file_base64)
                file_obj = BytesIO(decoded_file)
                result = await self.update_quote_file_from_bytes(quote_uid, file_obj)
                new_quote_url = result["quote_url"]
            except Exception as e:
                raise ValueError(f"Base64 file upload failed: {e}")
            
        updated_quote = await self.quote_repo.admin_update_quote(quote_uid, request, new_quote_url)
        
        if not updated_quote:
            raise ValueError(f"Quote with UID {quote_uid} not found")

        return jsonable_encoder(updated_quote)
        
    
    async def update_quote_file_from_bytes(self, quote_uid: str, file_obj: BytesIO):
        """
        Uploads a new quote PDF file to Amazon S3, replacing any existing version.

        If a file with the same name already exists in the S3 bucket, the current file 
        is renamed with an `_OLD` suffix before uploading the new one. The function 
        ensures that the latest PDF is always available under a predictable key format.

        Args:
            quote_uid (str): 
                The unique identifier (UUID) of the quote associated with the file.
            file_obj (BytesIO): 
                The in-memory file object containing the PDF data to upload.

        Returns:
            dict:
                A dictionary containing the following fields:
                - **quote_uid** (str): The unique identifier of the quote.
                - **quote_url** (str): The public URL of the uploaded PDF in S3.
                - **updated_at** (str): The ISO 8601 timestamp indicating when the upload occurred.

        Raises:
            botocore.exceptions.ClientError:
                If there is an issue communicating with the S3 service (e.g., insufficient permissions, 
                invalid bucket, or network errors).
        """
        s3 = boto3.client("s3")
        bucket_name = os.environ["FINANCE_AGREEMENTS_BUCKET"]        
        base_url = f"https://{bucket_name}.s3.amazonaws.com"
        
        current_key = f"pfa_{quote_uid}.pdf"
        old_key = f"pfa_{quote_uid}_OLD.pdf"

        
        try:
            s3.head_object(Bucket=bucket_name, Key=current_key)
            s3.copy_object(
                Bucket=bucket_name,
                CopySource={"Bucket": bucket_name, "Key": current_key},
                Key=old_key
            )
            s3.delete_object(Bucket=bucket_name, Key=current_key)
        except s3.exceptions.ClientError:
            pass
        
         
        s3.upload_fileobj(
            file_obj, 
            bucket_name, 
            current_key, 
            ExtraArgs={"ContentType": "application/pdf"}
        )        
        
        return {
            "quote_uid": quote_uid,
            "quote_url": f"{base_url}/{current_key}",
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
