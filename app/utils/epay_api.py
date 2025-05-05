import base64
from fastapi import HTTPException
import requests
import os
from app.utils.exceptions import GeneralException

class EPayAPI:
    
    def __init__(self):
        self = self

    def make_request(self, method: str, endpoint: str, body_data: dict = None, headers: dict = None):
        
        url = os.environ.get("EPAY_API_URL") + "/api/v1" + endpoint
        
        username = os.environ.get("EPAY_API_KEY")
        password = os.environ.get("EPAY_API_SECRET")

        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')

        self.headers = {
            'Authorization': f'Basic {encoded_credentials}',
        }

        if headers:
            for key, value in headers.items():
                self.headers[key] = value

        if method == "POST":
            response = requests.post(url, headers=self.headers, json=body_data)
        elif method == "GET":
            response = requests.get(url, headers=self.headers)
        elif method == "GETB":
            response = requests.get(url, headers=self.headers, json=body_data)
        elif method == "PATCH":
            response = requests.patch(url, headers=self.headers, json=body_data)
        elif method == "DELETE":
            response = requests.delete(url, headers=self.headers)
        else:
            raise HTTPException(status_code=400, detail="Invalid HTTP method")

        print("EPAYAPI - make_request - status: ", response.status_code)
        print("EPayAPI - make_request - response: ", response.json())
        
        if response.status_code not in [200, 201]:
            raise GeneralException(status_code=response.status_code, detail=response.json()["message"])

        return response