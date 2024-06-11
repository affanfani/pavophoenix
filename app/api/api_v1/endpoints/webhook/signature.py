import os

from fastapi import APIRouter, status
from fastapi.params import Body
from fastapi.requests import Request
from fastapi.responses import Response

from ...models.finance_agreement import FinanceAgreement, FinanceAgreementEsignStatus
from ...models.application import Application
from ...models.quote import Quote

from app.utils.email.email import generate_payment_email_content
from app.utils.email_queue import SQSMessageSender

from app.utils import logging

# Set up logger
logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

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

        await send_payment_email(agreement_data)
    
    if event == "user.document.complete":
        # update status to complete
        await FinanceAgreement.update_status(agreement_id, "completed")

    return Response(status_code=status.HTTP_200_OK)

async def send_payment_email(agreement_data):
    """
    Send email to insured with payment link
    """
    quote_object = Quote(uid=agreement_data["quote_uid"], new=False)
    quote = await quote_object.get_record()
    logger.info(f"Quote: {quote}")
    application = await Application.get_application_by_quote(agreement_data["quote_uid"])
    broker_email = application["broker_email"]
    logger.info(f"Broker email: {broker_email}")
    
    # send email to insured
    email_html = generate_payment_email_content(broker_email, quote)
    logger.info(f"Email HTML: {email_html}")
    sender_email = "hello@pavoinsure.com"
    recipient_email = broker_email
    subject = "Action Required: Down Payment for Premium Finance Loan Activation"

    region_name = "us-east-1"
    queue_name = os.environ.get("SQS_QUEUE_NAME", "dev-phoenix-email-sqs")

    # Message body
    message_body = {
        "sender_email": sender_email,
        "recipient_email": recipient_email,
        "subject": subject,
        "body_text": email_html,
    }

    logger.info(f"Message body: {message_body}")

    # Message attributes
    message_attributes = {
        "MessageType": {"DataType": "String", "StringValue": "Email"},
        "Priority": {"DataType": "Number", "StringValue": "1"},
    }

    sqs_sender = SQSMessageSender(region_name)
    message_id = sqs_sender.send_message(queue_name, message_body, message_attributes)

    if message_id:
        logger.info(f"Message sent successfully. Message ID: {message_id}")
    else:
        logger.error("Failed to send message.")