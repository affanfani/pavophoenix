
from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException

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


    def admin_update_quote(self, quote_uid: str, request: UpdateQuoteDTO) -> Optional[dict]:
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
        
        try:
            identifiers = json.loads(quote.external_identifiers)
        except (json.JSONDecodeError, TypeError):
            identifiers = {}

        # Actualizar solo el QuoteNumber
        if request.quote_number:
            identifiers["QuoteNumber"] = request.quote_number

        # Guardar el JSON actualizado como texto
        quote.external_identifiers = json.dumps(identifiers)
    
        for key, value in request.model_dump(exclude_none=True).items():
            if key != "quote_number" and hasattr(quote, key):
                setattr(quote, key, value)
                
        if hasattr(quote, "updated_at"):
            quote.updated_at = datetime.now(timezone.utc)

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
