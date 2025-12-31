import os
import base64
import requests

from app.core.log import logger
from app.utils.exceptions import GeneralException

class FinanceProAPI:
    """
    FinancePro API client for interacting with the REST endpoints of the FinancePro service.
    """
    
    def __init__(self, provider_short_name, account_number=None, log_import=False):
        self.log_import = log_import
        self.base_url_v1 = "https://secure.financepro.net/financepro/api/v1/accounts/"
        self.base_url_v2 = "https://secure.financepro.net/financepro/api/v2/quotes"
        self.account_number = account_number
        self.provider_short_name = provider_short_name.upper()
        self.username = os.getenv(f"PROVIDERS_{self.provider_short_name}_login_name".upper())
        # line is being changed : Previous = _password
        # _login_password should be used for the stetson,siuprem
        if self.provider_short_name in ["STETSON", "SIUPREM"]:
            self.password = os.getenv(f"PROVIDERS_{self.provider_short_name}_login_password".upper())
        else:
            self.password = os.getenv(f"PROVIDERS_{self.provider_short_name}_password".upper())
        self.importer_key = os.getenv(f"PROVIDERS_{self.provider_short_name}_key".upper())

    def generate_auth_headers(self):
        """
        Create the authentication header data for FinancePro API requests.
        This method encodes the username and password in base64 format and prepares the headers

        Args:
            None.
        
        Returns:
            dict: A dictionary containing the Authorization header and any additional headers required for the request.
        
        Raises:
            None.
        """

        credentials = f"{self.username}:{self.password or ''}".encode("utf-8")
        encoded_credentials = base64.b64encode(credentials).decode("utf-8")
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "VND.financepro.importerkey": self.importer_key
        }

        # Add optional headers if log_import is enabled
        if self.log_import:
            headers["VND.financepro.logimport"] = "true"
        return headers
    
    def fetch_account_details(self):
        """
        Fetch account details from FinancePro API to retrieve required IDs.

        Args:
            None.
        
        Returns:
            dict: A dictionary containing the account details, including policies and their IDs.
        
        Raises:
            Exception: If the request to the FinancePro API fails or if there is an issue with the response.
        """
        
        try:
            headers = self.generate_auth_headers()
            if self.provider_short_name in ["SIUPREM"]:
                url = f"{self.base_url_v1}{self.account_number}{'?identifier=AccountNumber'}"
            else:
                url = f"{self.base_url_v1}{self.account_number}"

            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            account_data = response.json()

            policies = account_data.get("policies")

            return {
                "policies": policies
            }
        except requests.RequestException as e:
            raise GeneralException(f"Failed to fetch account details: {str(e)}")
        
    def submit_quote(self, body_data, headers):
        """
        This endpoint is used to submit a request to create an endosement quote for an account.

        Args:
            body_data (dict): The data to be sent in the request body, containing details for the quote.
            headers (dict): The headers to be included in the request, including authentication and any other required headers.
        
        Returns:
            dict: A dictionary containing the response from the FinancePro API, which may include the quote details or error messages.
        
        Raises:
            None.
        """
        
        url = f"{self.base_url_v1}{self.account_number}/quotes"
        try:
            response = requests.post(url, json=body_data, headers=headers)
            response_data = response.json()

            # Handle specific status codes
            if response.status_code == 400:
                logger.error("Validation error occurred while submitting quote.", extra={"response": response_data.get("message")})
                for error in response_data.get("data", []):
                    logger.error("Field", extra={"field": error.get("field"), "errors": error.get("errors")})
            elif response.status_code == 500:
                logger.error("Server error occurred while submitting quote.", extra={"response": response_data.get("message"), "auditLogId": response_data.get("data", {}).get("auditLogId")})
            
            return response_data
        except requests.RequestException as e:
            logger.error("Request failed while submitting quote.", extra={"error": str(e)})
            return {"error": str(e)}

    def get_account_details(self):
        """
        Fetch account details from FinancePro API to retrieve required IDs.

        Args:
            None.
        
        Returns:
            dict: A dictionary containing the account details, including policies and their IDs.
        
        Raises:
            Exception: If the request to the FinancePro API fails or if there is an issue with the response.
        """

        try:
            headers = self.generate_auth_headers()
            if self.provider_short_name in ["SIUPREM"]:
                url = f"{self.base_url_v1}{self.account_number}{'?identifier=AccountNumber'}"
            else:
                url = f"{self.base_url_v1}{self.account_number}"
            
            logger.info("Fetching account details from FinancePro API")
            logger.info(url)
            logger.info(headers)
            response = requests.get(url=url, headers=headers)
        except requests.RequestException as e:
            raise GeneralException(f"Failed to get account details: {str(e)}")
        
        try:
            response.raise_for_status()
        except requests.HTTPError as http_err:
            # handle non-2xx here
            logger.error(f"HTTP error: {http_err}")
            raise GeneralException(f"Failed to get account details HTTPError: {str(http_err)}")

        if response.headers.get("Content-Type", "").startswith("application/json"):
            account_data = response.json()
        else:
            logger.warning("Get Account Details Expected JSON but got %s", response.text)
            account_data = None

        return account_data
        
        
    def get_quote_details(self, quote_number):
        """
        Fetch quote details from FinancePro API to retrieve required IDs.

        Args:
            None.
        
        Returns:
            dict: A dictionary containing the quote details, including policies and their IDs.
        
        Raises:
            Exception: If the request to the FinancePro API fails or if there is an issue with the response.
        """

        try:
            headers = self.generate_auth_headers()
            url = f"{self.base_url_v2}?quoteNumber={quote_number}"
            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            quote_data = response.json()

            return quote_data
        except requests.RequestException as e:
            raise GeneralException(f"Failed to get quote details: {str(e)}")