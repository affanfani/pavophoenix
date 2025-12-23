from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.schemas.rpa.rpa_jobs import (RpaJobApplication, RpaJobQuote)
from app.schemas.rpa.application_payment import ApplicationPaymentRequestDTO

from app.services.rpa_job import RPAJOBS
from app.utils import logging
import os

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

router = APIRouter()

@router.patch("/quote")
async def rpa_quote_status_verify(
    quote_data: RpaJobQuote,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:external_identifier", "*:api"]))
):
    rpa_quote_status_verify = RPAJOBS(db)

    data = {
        "Quote Number": quote_data.quote_number, 
        "Account Number": quote_data.account_number,
    }
    logger.info(f"Record from the finance Pro: {data}")

    return await rpa_quote_status_verify.rpa_quote_status_verify(quote_data.quote_number, quote_data.account_number)


@router.patch("/application")
async def rpa_application_status_verify(
    application_data: RpaJobApplication,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:application_status", "*:api"]))
):
    rpa_quote_status_verify = RPAJOBS(db)
    data = {
        "Quote Number": application_data.quote_number,
        "Account Status": application_data.account_status,
    }
    logger.info(f"Record from the finance Pro: {data}")

    return await rpa_quote_status_verify.rpa_application_status_verify(application_data.quote_number , application_data.account_status)

@router.post("/application/payment/fee")
async def rpa_application_payment_fee(
    application_payment_data: ApplicationPaymentRequestDTO,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application_payment_fee", "*:api"]))
):
    rpa_application_payment = RPAJOBS(db)
    data = {
        "Quote Number": application_payment_data.quote_number,
        "Payment Request": application_payment_data.payment_request,
    }
    logger.info(f"Record from the finance Pro: {data}")

    return await rpa_application_payment.rpa_application_payment_fee(application_payment_data.quote_number, application_payment_data.payment_request) 


@router.post("/application/status/voided")
async def set_application_voided(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application_status_voided", "*:api"]))
):
    logger.info("Setting application to voided after 35 days of creation.")

    rpa_application_status_voided = RPAJOBS(db)
    return await rpa_application_status_voided.set_application_voided()

@router.get("/accounts")
async def get_accounts(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:accounts", "*:api"]))
):
    logger.info("Getting all accounts.")

    rpa_get_accounts = RPAJOBS(db)
    return await rpa_get_accounts.get_all_account_numbers()


@router.get("/application/status/completed/check")
async def check_applications_for_completion(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:application_status_completed", "*:api"]))
):
    logger.info("Checking applications eligible for completion (DRY RUN)")
    
    rpa_application_completion = RPAJOBS(db)
    return await rpa_application_completion.check_applications_for_completion()


@router.post("/application/status/completed")
async def set_applications_completed(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["post:application_status_completed", "*:api"]))
):
    logger.info("Processing applications for completion")
    
    rpa_application_completion = RPAJOBS(db)
    return await rpa_application_completion.set_applications_completed()


@router.post("/application/status/firstlink")
async def sync_firstlink_application_statuses(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["*:api"]))
):
    logger.info("Starting FIRSTLink application status sync job")

    rpa_application_completion = RPAJOBS(db)
    await rpa_application_completion.sync_firstlink_application_statuses()
    
    return {"message": "FirstLink application status sync completed successfully."}
