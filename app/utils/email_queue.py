import json
import os
import boto3
from aws_lambda_powertools.logging import Logger
from aws_lambda_powertools.tracing import Tracer

logger = Logger()
tracer = Tracer()


class SQSMessageSender:
    def __init__(self, region_name):
        self.sqs_client = boto3.client("sqs", region_name=region_name)

    @tracer.capture_method
    def send_message(self, queue_name, message_body, message_attributes):
        try:
            # Get the queue URL by name
            queue_url = self.sqs_client.get_queue_url(QueueName=queue_name)["QueueUrl"]
            logger.info(f"{queue_url}")

            # Prepare the message parameters
            response = self.sqs_client.send_message(
                QueueUrl="https://sqs.us-east-1.amazonaws.com/318108814388/dev-phoenix-email-sqs",
                MessageBody=json.dumps(message_body),
                MessageAttributes=message_attributes,
            )

            return response["MessageId"]

        except Exception as e:
            logger.error("An error occurred: %s", e)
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
