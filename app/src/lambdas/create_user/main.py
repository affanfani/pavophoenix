from typing import Dict, Any
from pydantic import BaseModel
from models import User, Response

class CreateUserRequest(BaseModel):
    body: User

def create_user(event: Dict[str, Any], context: Any) -> Response:
    # Parse the request body
    try:
        request = CreateUserRequest.parse_raw(event['body'])
    except Exception as e:
        # If parsing fails, return a 400 Bad Request error with a helpful message
        return {
            'statusCode': 400,
            'body': {'error': 'Invalid request body'}
        }

    # Retrieve the user from the request body
    user = request.body

    # Add data validation and business logic here
    # Check if the user exists in the database and throw an error if they do
    # If the user does not exist, create a new user in the database

    # Publish message to SNS topic
    message = {'user_id': user.id}
    sns_client.publish(TopicArn=SNS_TOPIC_ARN, Message=json.dumps(message))

    # Return a successful response
    return {
        'statusCode': 200,
        'body': {'message': 'User created successfully'}
    }

