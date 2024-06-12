# Endpoint that sends all quotes by application uid to the insured.
import os

from fastapi import APIRouter, Body  # , Depends, HTTPException
from fastapi.responses import HTMLResponse

from app.api.api_v1.models.insured import get_insured_email_for_insured_uid

from ..models.application import get_insured_uid_for_application_uid
from ..models import quote as qt, base

from app.utils.email.email import generate_email_content
from app.utils.email_queue import SQSMessageSender
from app.utils import logging

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

router = APIRouter()

class SendQuotesData(base.PavoBase):
    email: str


# Get quotes by application UID then send email to insured.
@router.post("/{uid}")
@router.post("/{uid}/")
async def send_quotes_for_application(
    uid: str,
    data: SendQuotesData = Body(...),
) -> object:

    quotes = await qt.get_quotes_by_application_uid(uid)
    # Filter to only verified quotes
    quotes = [quote for quote in quotes if quote.verified]
    email_html = generate_email_content(quotes)

    # Usage
    sender_email = f"PAVO Insure <noreply@pavoinsure.com>"
    #recipient_uid = await get_insured_uid_for_application_uid(uid)
    #recipient_email = await get_insured_email_for_insured_uid(recipient_uid)
    recipient_email = data.email
    subject = "Premium Finance Quotes from your Broker"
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

    return HTMLResponse(content=email_html)
