import os
import base64
import requests

class FinanceProAPI:

    def __init__(self, log_import=False):
        self.log_import = log_import
        self.base_url = f'http://secure.financepro.net/financepro/api/v1/accounts/'

    def generate_auth_headers(self):
        
        username = os.getenv("FINANCE_PRO_USERNAME")
        password = os.getenv("FINANCE_PRO_PASSWORD")
        importer_key = os.getenv("FINANCE_PRO_IMPORTER_KEY")

        if not username or not password:
            raise ValueError("Both FINANCE_PRO_USERNAME and FINANCE_PRO_PASSWORD must be set in the environment variables.")

        credentials = f"{username}:{password}".encode("utf-8")
        encoded_credentials = base64.b64encode(credentials).decode("utf-8")

        headers = {
            "Authorization": f"Basic {encoded_credentials}",
            "VND.financepro.importerkey": importer_key
        }

        # Add optional headers if log_import is enabled
        if self.log_import:
            headers["VND.financepro.logimport"] = "true"

        return headers
    
    def fetch_account_details(self):
        """
        Fetch account details from FinancePro API to retrieve required IDs.
        """
        try:
            response = requests.get(self.base_url, headers=self.generate_auth_headers)
            response.raise_for_status()
            account_data = response.json()

            # Extract IDs (modify keys based on actual API response)
            return {
                "insuranceCompanyID": account_data.get("insuranceCompanyID"),
                "generalAgentID": account_data.get("generalAgentID"),
                "policyID": account_data.get("policies")
            }
        except requests.RequestException as e:
            raise Exception(f"Failed to fetch account details: {str(e)}")
        
    def submit_quote(self, body_data, headers):
        
        account_id = os.getenv("FINANCE_PRO_ACCOUNT_ID")
        url = f"{self.base_url}{account_id}/quotes"
        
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
