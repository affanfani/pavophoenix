from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.middleware.oauth import require_scopes
from app.db.database import session_scope
from app.models.provider.provider import Provider
from app.schemas.rpa.rpa_jobs import RpaAccountDetails

from app.services.rpa_job_api import RpaJobApi
from app.utils import logging
import os

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))


router = APIRouter()

@router.post("/api")
async def rpa_account_job(
    body_data: RpaAccountDetails,
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["get:account_details", "*:api"]))
):
    logger.info(f"Received body data: {body_data}")
    account_details = RpaJobApi(db, body_data.provider_name)

    return await account_details.rpa_account_job(body_data.quote_data.account_number)

@router.patch("/payment/status")
async def rpa_payment_status(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:payment_status", "*:api"]))
):

    payment_status = RpaJobApi(db)

    return await payment_status.rpa_payment_status()

@router.post("/payment/records")
async def rpa_payment_records(
    db: Session = Depends(session_scope),
    _=Depends(require_scopes(["patch:payment_records", "*:api"]))
):
    # providers for headers
    providers: list = ["AGILE", "CAPITAL", "STETSON"]

    results = {}
    for provider in providers:
        payment_status = RpaJobApi(db, provider)
        results[provider] = await payment_status.rpa_payment_records()

    print("-->", results)

    return results
