import base64
import os
import requests
from fastapi import HTTPException
from app.utils.exceptions import GeneralException
from app.utils.api_log_decorator import log_api_call


class EPayAPI:

    def __init__(self):
        self = self

    @log_api_call(api_name="Epay")
    async def make_request(
        self, method: str, endpoint: str, body_data: dict = None, headers: dict = None
    ):
        url = os.environ.get("EPAY_API_URL") + "/api/v1" + endpoint

        username = os.environ.get("EPAY_API_KEY")
        password = os.environ.get("EPAY_API_SECRET")

        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode("utf-8")).decode(
            "utf-8"
        )

        self.headers = {
            "Authorization": f"Basic {encoded_credentials}",
        }

        if headers:
            for key, value in headers.items():
                self.headers[key] = value

        try:
            response = None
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

            # Get response data for error checking
            try:
                response_data = response.json()
            except:
                response_data = response.text

            if response.status_code not in [200, 201]:
                raise GeneralException(
                    status_code=response.status_code,
                    detail=response_data.get("message", "Error in external API"),
                )

            return response

        except (HTTPException, GeneralException):
            # These exceptions will be logged by the decorator
            raise

        except Exception as e:
            # Other exceptions will also be logged by the decorator
            raise GeneralException(status_code=500, detail=str(e))
