import os
import time
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from typing import Any

class Slack:
    def __init__(self):
        self.client = WebClient(token=os.environ.get("SLACK_TOKEN"))
    
    def send_message(self, message: str, channel: str = "#phoenix-prod-errors"):
        # check if ENV is set to LOCAL or DEV
        env = os.environ.get("ENV")
        print(f"ENV: {env}")
        if env is None:
            print("Warning: ENV variable not set. Assuming default value LOCAL.")
            env = "local"
        
        if env.lower() in ["local", "dev", "stg"]:
            print(f"{time.time()} Message would be sent: {message}")
        else:
            try:
                response = self.client.chat_postMessage(
                    channel=channel,
                    text=message
                )
                print(f"Message sent: {response['ts']}")
            except SlackApiError as e:
                print(f"Error sending message: {e.response['error']}")