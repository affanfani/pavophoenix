import os
import base64
import requests

class FinanceProAPI:

    def __init__(self, provider_short_name, account_number, log_import=False):
        self.log_import = log_import
        self.base_url = f'http://secure.financepro.net/financepro/api/v1/accounts/'
        self.account_number = account_number
        self.provider_short_name = provider_short_name
        self.username = os.getenv(f"PROVIDERS_{self.provider_short_name}_login_name".upper())
        self.password = os.getenv(f"PROVIDERS_{self.provider_short_name}_password".upper())
        self.importer_key = os.getenv(f"PROVIDERS_{self.provider_short_name}_key".upper())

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

        print("Headers:", headers)
        
        return headers
    
    def fetch_account_details(self):
        print("Fetching account details")
        
        """
        Fetch account details from FinancePro API to retrieve required IDs.
        """
        try:
            headers = self.generate_auth_headers()
            url = f"{self.base_url}{self.account_number}"
            
            response = requests.get(url=url, headers=headers)
            response.raise_for_status()
            account_data = response.json()

            policies = account_data.get("policies")

            policies_array = []
            for policy in policies:
                policies_array.append({
                    "id": policy.get("id"),
                    "coverageType": policy.get("coverageType"),
                    "insuranceCompanyID": policy.get("insuranceCompanyID"),
                    "generalAgentID": policy.get("generalAgentID"),
                })

            # Extract IDs (modify keys based on actual API response)
            return {
                "policies": policies_array,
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
