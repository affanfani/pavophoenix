import os
import base64
import requests

class FinanceProAPI:

    def __init__(self, provider_short_name, account_number=None, log_import=False):
        self.log_import = log_import
        self.base_url_v1 = f'https://secure.financepro.net/financepro/api/v1/accounts/'
        self.base_url_v2 = f'https://secure.financepro.net/financepro/api/v2/quotes'
        self.account_number = account_number
        self.provider_short_name = provider_short_name
        self.username = os.getenv(f"PROVIDERS_{self.provider_short_name}_login_name".upper())
        self.password = os.getenv(f"PROVIDERS_{self.provider_short_name}_password".upper())
        self.importer_key = os.getenv(f"PROVIDERS_{self.provider_short_name}_key".upper())

        print(f"Username: {self.username}")
        print(f"Password: {self.password}")
        print(f"Importer Key: {self.importer_key}")

    def generate_auth_headers(self):
        
        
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
        print("Fetching account details")
        
        """
        Fetch account details from FinancePro API to retrieve required IDs.
        """
        try:
            headers = self.generate_auth_headers()
            url = f"{self.base_url_v1}{self.account_number}"
            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            account_data = response.json()

            policies = account_data.get("policies")

            # Extract IDs (modify keys based on actual API response)
            return {
                "policies": policies
            }
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch account details: {str(e)}")
        
    def submit_quote(self, body_data, headers):
        
        url = f"{self.base_url_v1}{self.account_number}/quotes"
        try:
            response = requests.post(url, json=body_data, headers=headers)
            response_data = response.json()

            # Handle specific status codes
            if response.status_code == 400:
                print("Validation Error:", response_data.get("message"))
                for error in response_data.get("data", []):
                    print(f"Field: {error.get('field')}, Errors: {error.get('errors')}")
            elif response.status_code == 500:
                print("Server Error:", response_data.get("message"))
                print("Audit Log ID:", response_data.get("data", {}).get("auditLogId"))
            else:
                print("Response:", response_data)

            return response_data
        except requests.RequestException as e:
            print("Request failed:", str(e))
            return {"error": str(e)}

    def get_account_details(self):
        print("get account details")
        
        """
        get account details from FinancePro API to retrieve required IDs.
        """
        try:
            headers = self.generate_auth_headers()
            url = f"{self.base_url_v1}{self.account_number}"
            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            account_data = response.json()

            return account_data
        except requests.RequestException as e:
            raise Exception(f"Failed to get account details: {str(e)}")
        
    def get_quote_details(self, quote_number):
        print("get quote details")
        
        """
        get quote details from FinancePro API to retrieve required IDs.
        """
        try:
            headers = self.generate_auth_headers()
            url = f"{self.base_url_v2}?quoteNumber={quote_number}"
            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            quote_data = response.json()

            return quote_data
        except requests.RequestException as e:
            raise Exception(f"Failed to get quote details: {str(e)}")