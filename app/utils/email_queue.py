import json
import os
import boto3

from app.utils import logging

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))


class SQSMessageSender:
    def __init__(self, region_name):
        self.sqs_client = boto3.client("sqs", region_name=region_name)

    def send_message(self, queue_name, message_body, message_attributes):
        try:
            # Get the queue URL by name
            # queue_url = self.sqs_client.get_queue_url(QueueName=queue_name)["QueueUrl"]
            # print(f"queue url {queue_url}")
            # Prepare the message parameters
            environment = os.environ.get("ENV")

            account_ids = {
                    "prod": "090120836790",
                    "dev": "318108814388"
            }

            if environment in account_ids:
                account_id = account_ids[environment]
                logger.info(f"{environment} env")
                logger.info(f"ACCOUNT_ID {environment} {account_id}")
            else:
                logger.error("[ERROR] Invalid environment variable")
                raise ValueError("Invalid environment setting")

            SQS_QUEUE_URL = f"https://sqs.us-east-1.amazonaws.com/{account_id}/{environment}-phoenix-email-sqs"
            logger.info(f"Send Quotes SQS_QUEUE_URL for {environment} env -{SQS_QUEUE_URL}")

            response = self.sqs_client.send_message(
                QueueUrl=SQS_QUEUE_URL,
                MessageBody=json.dumps(message_body),
                MessageAttributes=message_attributes,
            )

            return response["MessageId"]

        except Exception as e:
            logger.error(f"An error occurred: {e}")
            return None


# Usage

# region_name = 'us-east-1'
# queue_name = os.environ.get('SQS_QUEUE_NAME')
# # Message body
# message_body = {
#     "sender_email": "noreply@pavoinsure.com",
#     "recipient_email": "benjamin@finsure.us",
#     "subject": "Email from Lambda",
#     "body_text": "Lorem ipsum dolor sit amet, qui minim labore adipisicing minim sint cillum sint consectetur cupidatat."
# }
#
# # Message attributes
# message_attributes = {
#     'MessageType': {
#         'DataType': 'String',
#         'StringValue': 'Email'
#     },
#     'Priority': {
#         'DataType': 'Number',
#         'StringValue': '1'
#     }
# }
#
#
# sqs_sender = SQSMessageSender(region_name)
# message_id = sqs_sender.send_message(queue_name, message_body,message_attributes)
#
# if message_id:
#     print("Message sent successfully. Message ID:", message_id)
# else:
#     print("Failed to send message.")
