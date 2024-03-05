import os

from fastapi import APIRouter, status
from fastapi.params import Body
from fastapi.requests import Request
from fastapi.responses import Response

from ...models.finance_agreement import FinanceAgreement, FinanceAgreementEsignStatus
from ...models.application import Application

from aws_lambda_powertools import Logger

# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))

router = APIRouter()

EVENTS = [
    "user.document.fieldinvite.sent",
    "user.document.fieldinvite.signed",
    "user.document.complete"
]

@router.post("/", include_in_schema=False)

async def signature_webhook(
    request: Request,
):
    """
    This will execute each time we get an update from the signNow webhook with event updates.
    """
    event_data = await request.json()  # Assuming JSON payload
    event = event_data['meta']['event']
    
    # check event
    if event not in EVENTS:
        logger.info(f"Event not in list: {event}")
        return Response(status_code=status.HTTP_200_OK)
    
    agreement_data = await FinanceAgreement.get_agreement(event_data['content']['document_id'])
    agreement_id = agreement_data["agreement_id"]
    
    if event in ("user.document.fieldinvite.sent", "user.document.fieldinvite.signed"):
        # update status to sent
        signer = event_data["content"]["signer"]
        await FinanceAgreementEsignStatus.add_esign_status(agreement_id, signer, event)

    if event == "user.document.fieldinvite.signed":
        # get signer emails from application
        application = await Application.get_application_by_quote(agreement_data["quote_uid"])
        
        if signer == application["insured_signature_email"]:
            await FinanceAgreement.update_status(agreement_id, "insured_signed")
    
    if event == "user.document.complete":
        # update status to complete
        await FinanceAgreement.update_status(agreement_id, "completed")

    return Response(status_code=status.HTTP_200_OK)
