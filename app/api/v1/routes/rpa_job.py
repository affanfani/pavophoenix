from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.quote import rpa_job_quote
from app.schemas.application import rpa_job_application
from app.schemas.rpa.application_payment import ApplicationPaymentRequestDTO

from app.services.rpa_job import RPAJOBS
from app.utils import logging
import os

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))



router = APIRouter()

@router.patch("/quote")
async def rpa_quote_status_verify(
    quote_data: rpa_job_quote,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:external_identifier", "*:api"]))
):
    rpa_quote_status_verify = RPAJOBS(db)

    data = {
        "Account Number": quote_data.account_number,
        "Quote Number": quote_data.quote_number,
    }
    logger.info(f"Record from the finance Pro: {data}")

    return await rpa_quote_status_verify.rpa_quote_status_verify(quote_data.quote_number, quote_data.account_number)


@router.patch("/application")
async def rpa_application_status_verify(
    application_data: rpa_job_application,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application_status", "*:api"]))
):
    rpa_quote_status_verify = RPAJOBS(db)
    data = {
        "quote Number": application_data.quote_number,
        "Account Status": application_data.account_status,
    }
    logger.info(f"Record from the finance Pro: {data}")

    return await rpa_quote_status_verify.rpa_application_status_verify(application_data.quote_number , application_data.account_status)

@router.post("/application/payment/fee")
async def rpa_application_payment_fee(
    application_payment_data: ApplicationPaymentRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application_payment_fee", "*:api"]))
):
    rpa_application_payment = RPAJOBS(db)
    data = {
        "quote Number": application_payment_data.quote_number,
        "Account Status": application_payment_data.payment_request,
    }
    logger.info(f"Record from the finance Pro: {data}")

    await rpa_application_payment.rpa_application_payment_fee(application_payment_data.quote_number, application_payment_data.payment_request) 
