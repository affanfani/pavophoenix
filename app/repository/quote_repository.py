
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException
import ast

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application.quote import Quote
from app.schemas.quote import UpdateQuoteDTO
import json
from app.constants import constants
from app.core.log import logger       


class QuoteRepository:
    def __init__(self, db: Session):
        self.db = db


    async def admin_update_quote(self, quote_uid: str, request: UpdateQuoteDTO, new_quote_url: str = None) -> Optional[dict]:
        """
        Updates an existing quote record in the database, including its metadata and external identifiers.

        This method retrieves a quote by its unique UID, merges any existing `external_identifiers`
        with new values provided in the update request, and optionally updates the quote's file URL
        if a new file has been uploaded to S3. The method ensures that existing identifiers are preserved
        unless explicitly overwritten in the incoming payload.

        Args:
            quote_uid (str):
                The unique identifier (UID) of the quote to be updated.
            request (UpdateQuoteDTO):
                The data transfer object containing updated fields for the quote.
            new_quote_url (str, optional):
                The new file URL associated with the quote, typically returned after uploading 
                a replacement PDF to S3. Defaults to None.

        Returns:
            Optional[dict]:
                A dictionary representing the updated quote record, including key fields such as:
                - **quote_uid** (str): The unique identifier of the quote.
                - **apr** (float): The annual percentage rate.
                - **amount_financed** (float): The financed amount.
                - **finance_charge** (float): The finance charge applied.
                - **due_at_signing** (float): The amount due at signing.
                - **first_payment_due** (str): The first payment due date.
                - **number_of_payments** (int): The total number of payments.
                - **external_identifiers** (str): A JSON-encoded string containing merged identifiers.
                - **quote_url** (str): The public URL of the updated quote document.

                Returns None if the quote record does not exist.

        Raises:
            SQLAlchemyError:
                If a database error occurs while updating the quote.
            json.JSONDecodeError:
                If the `external_identifiers` field contains malformed JSON data.
        """
        logger.info(
            constants.LOGGER_INFO_ADMIN_UPDATE_QUOTE_REPO,
            extra={
                "quote_uid": quote_uid,
                "request": request.model_dump(exclude_none=True, exclude_unset=True)
            }
        ) 
        
        query = select(Quote).where(
            Quote.quote_uid == quote_uid,
            Quote.deleted_at.is_(None)
        )

        result = self.db.execute(query)
        quote = result.scalar_one_or_none()

        if not quote:
            return None
        
        identifiers = {}
        
        if quote.external_identifiers:
            raw_value = quote.external_identifiers.strip()
            try:
                identifiers = json.loads(raw_value)
            except json.JSONDecodeError:
                try:
                    identifiers = ast.literal_eval(raw_value)
                except Exception:
                    identifiers = {}
                    

        if request.quote_number is not None:
            identifiers["QuoteNumber"] = request.quote_number.strip()
            
        if request.account_number  is not None and request.account_number.strip() != '':
            identifiers["AccountNumber"] = request.account_number.strip()
        else:
            identifiers.pop("AccountNumber", None)    

        if request.external_identifiers:
            try:
                new_identifiers = json.loads(request.external_identifiers)
                identifiers.update(new_identifiers)              
            except (json.JSONDecodeError, TypeError):
                pass
                
        quote.external_identifiers = str(identifiers).replace('"', "'")
        
        for key, value in request.model_dump(exclude_unset=True).items():
            if key not in ["quote_number", "account_number","external_identifiers"] and hasattr(quote, key):
                setattr(quote, key, value)
                
        if hasattr(quote, "updated_at"):
            quote.updated_at = datetime.now(timezone.utc)

        if new_quote_url:
            quote.quote_url = new_quote_url
        
        if quote.provider_uid in ["prov_2iSLb4MAyRpPBOHVDaOk1aBKSPa", "prov_2oCrYhrD7UEqKb5DfYWFwXpchqJ"]:
            quote.quote_id = request.quote_number
            
        #quote.quote_id = None
        # Save changes
        self.db.add(quote)
        self.db.commit()
        self.db.refresh(quote)

        # Return the quote updated like dict
        return {
            "quote_uid": quote.quote_uid,
            "apr": quote.apr,
            "amount_financed": quote.amount_financed,
            "finance_charge": quote.finance_charge,
            "due_at_signing": quote.due_at_signing,
            "first_payment_due": quote.first_payment_due,
            "number_of_payments": quote.number_of_payments,
            "first_payment_due": quote.first_payment_due,
            "external_identifiers": quote.external_identifiers,
            "quote_url": quote.quote_url
        } 
