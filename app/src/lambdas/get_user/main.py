import json
import os
import boto3
from typing import TypedDict, Optional
from models import User

# Create an SNS client to publish messages to the SNS topic
sns_client = boto3.client('sns')

def get_user(event, context) -> dict:
    user_id: Optional[str] = event.get('pathParameters', {}).get('user_id')

    if not user_id:
        # Return an error message if the user ID is missing
        return {
            'statusCode': 400,
            'body': json.dumps({'error': 'User ID is required'})
        }

    # Publish a message to the SNS topic to get the user from the database
    sns_client.publish(
        TopicArn=os.environ['GET_USER_TOPIC_ARN'],
        Message=json.dumps({'user_id': user_id})
    )

    # Return an empty response to the client, since the message has been sent to the queue
    return {
        'statusCode': 200,
        'body': json.dumps({})
    }

