import os
from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from app.utils.email.email import generate_mock_email_content
from app.utils.email_queue import SQSMessageSender

router = APIRouter()


@router.get("/", include_in_schema=False)
async def say_hello():
    # Return the mock email content for now.
    # return {"message": "Hello from Pavo!"}
    # This will return as raw html
    email_html = "<h1>Hello from Pavo!</h1>"

    """
    # Usage

    region_name = "us-east-1"
    queue_name = "dev-phoenix-email-sqs"
    # Message body
    message_body = {
        "sender_email": "noreply@pavoinsure.com",
        "recipient_email": "geoff@pavoinsure.com",
        "subject": "Email from Lambda",
        "body_text": email_html,
    }

    # Message attributes
    message_attributes = {
        "MessageType": {"DataType": "String", "StringValue": "Email"},
        "Priority": {"DataType": "Number", "StringValue": "1"},
    }

    sqs_sender = SQSMessageSender(region_name)
    message_id = sqs_sender.send_message(queue_name, message_body, message_attributes)

    if message_id:
        print("Message sent successfully. Message ID:", message_id)
    else:
        print("Failed to send message.")
    """

    return HTMLResponse(content=email_html)
