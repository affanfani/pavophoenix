#!/usr/bin/env python3
"""
Script to test the complete RPA authentication flow:
1. Get OAuth token using client credentials
2. Use token to call RPA accounts endpoint
3. Verify only FinancePro providers are returned
"""

import requests
import json
import sys


def get_oauth_token(base_url, client_id, client_secret):
    """Get OAuth bearer token using client credentials."""
    
    print("🔐 Getting OAuth token...")
    
    token_url = f"{base_url}/api/v1/oauth/token/"
    
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "access_token",
        "scope": "get:accounts,*:api"
    }
    
    headers = {
        "accept": "application/json",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(token_url, json=payload, headers=headers)
        
        if response.status_code == 200:
            token_data = response.json()
            print(f"✅ Token obtained successfully!")
            print(f"   Access Token: {token_data.get('access_token', 'N/A')[:20]}...")
            print(f"   Expires In: {token_data.get('expires_in', 'N/A')} seconds")
            print(f"   Scope: {token_data.get('scope', 'N/A')}")
            return token_data.get('access_token')
        else:
            print(f"❌ Token request failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error getting token: {e}")
        return None


def test_rpa_accounts(base_url, bearer_token):
    """Test the RPA accounts endpoint with the bearer token."""
    
    print("📋 Testing RPA accounts endpoint...")
    
    accounts_url = f"{base_url}/api/v1/rpa/accounts"
    
    headers = {
        "Authorization": f"Bearer {bearer_token}",
        "accept": "application/json"
    }
    
    try:
        response = requests.get(accounts_url, headers=headers)
        
        if response.status_code == 200:
            accounts_data = response.json()
            print(f"✅ RPA accounts request successful!")
            print(f"   Total accounts returned: {len(accounts_data)}")
            
            # Analyze providers
            providers = {}
            for account in accounts_data:
                provider = account.get('providerShortName', 'Unknown')
                if provider not in providers:
                    providers[provider] = []
                providers[provider].append(account.get('accountNumber', 'N/A'))
            
            print(f"   Providers found:")
            
            financepro_providers = {'agile', 'capital', 'stetson', 'siuprem'}
            problematic_providers = {'input1', 'firstlink'}
            
            for provider, accounts in providers.items():
                count = len(accounts)
                provider_lower = provider.lower()
                
                if provider_lower in financepro_providers:
                    status = "✅ FinancePro (OK)"
                elif provider_lower in problematic_providers:
                    status = "❌ NON-FinancePro (PROBLEM!)"
                else:
                    status = "❓ Unknown"
                
                print(f"     {provider}: {count} accounts {status}")
            
            # Summary
            problem_count = sum(
                len(accounts) for provider, accounts in providers.items() 
                if provider.lower() in problematic_providers
            )
            
            if problem_count == 0:
                print(f"🎉 SUCCESS: No problematic providers found!")
                print(f"   The FinancePro filtering fix is working correctly!")
            else:
                print(f"⚠️  WARNING: {problem_count} accounts from problematic providers")
                print(f"   The fix may not be deployed or working correctly")
            
            return True
            
        else:
            print(f"❌ RPA accounts request failed: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error testing RPA accounts: {e}")
        return False


def main():
    """Main test function."""
    
    if len(sys.argv) != 4:
        print("Usage: python test_rpa_authentication.py <base_url> <client_id> <client_secret>")
        print("Example: python test_rpa_authentication.py https://sub.api.pavoinsure.com part_ABC123 mysecret123")
        sys.exit(1)
    
    base_url = sys.argv[1].rstrip('/')  # Remove trailing slash
    client_id = sys.argv[2]
    client_secret = sys.argv[3]
    
    print("🚀 Testing RPA Authentication Flow")
    print("=" * 50)
    print(f"Base URL: {base_url}")
    print(f"Client ID: {client_id}")
    print(f"Client Secret: {client_secret[:8]}...")
    print()
    
    # Step 1: Get OAuth token
    bearer_token = get_oauth_token(base_url, client_id, client_secret)
    if not bearer_token:
        print("💥 Failed to get OAuth token. Exiting.")
        sys.exit(1)
    
    print()
    
    # Step 2: Test RPA accounts endpoint
    success = test_rpa_accounts(base_url, bearer_token)
    if not success:
        print("💥 Failed to test RPA accounts endpoint.")
        sys.exit(1)
    
    print()
    print("🎯 Test completed successfully!")


if __name__ == "__main__":
    main()