#!/usr/bin/env python3
"""
Find existing applications in DEV database to use for race condition testing.

Usage:
python find_dev_applications.py <api_url> <auth_token>
"""

import asyncio
import aiohttp
import json
import sys

async def find_applications(api_url, auth_token):
    """Find existing applications in the DEV database"""
    
    headers = {
        "Content-Type": "application/json"
    }
    
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    print("🔍 Searching for Applications in DEV Database")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        
        # Try the list endpoint
        try:
            print("📋 Trying /api/v1/applications/list...")
            async with session.get(f"{api_url}/api/v1/applications/list", headers=headers) as response:
                if response.status == 200:
                    apps = await response.json()
                    print(f"✅ Found {len(apps)} applications!")
                    
                    # Show first few applications
                    for i, app in enumerate(apps[:5]):
                        app_uid = app.get('uid', 'N/A')
                        app_type = app.get('type', 'N/A')
                        agency = app.get('agency', {}).get('name', 'N/A') if app.get('agency') else 'N/A'
                        print(f"  {i+1}. UID: {app_uid}")
                        print(f"     Type: {app_type}")
                        print(f"     Agency: {agency}")
                        print()
                    
                    if len(apps) > 5:
                        print(f"... and {len(apps) - 5} more applications")
                    
                    # Return first application UID for testing
                    if apps:
                        return apps[0].get('uid')
                        
                else:
                    text = await response.text()
                    print(f"❌ List failed with status {response.status}: {text[:200]}")
                    
        except Exception as e:
            print(f"❌ Error getting application list: {e}")
        
        # Try getting application details endpoint without UID (might show available endpoints)
        try:
            print("\n📍 Trying base applications endpoint...")
            async with session.get(f"{api_url}/api/v1/applications", headers=headers) as response:
                print(f"Status: {response.status}")
                if response.status == 200:
                    text = await response.text()
                    print(f"Response: {text[:300]}...")
                    
        except Exception as e:
            print(f"Error: {e}")
        
        return None

async def test_application_exists(api_url, auth_token, app_uid):
    """Test if a specific application exists"""
    headers = {
        "Content-Type": "application/json"
    }
    
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(f"{api_url}/api/v1/applications/{app_uid}", headers=headers) as response:
                if response.status == 200:
                    app_data = await response.json()
                    print(f"✅ Application {app_uid} exists!")
                    print(f"   Type: {app_data.get('type', 'N/A')}")
                    print(f"   Status: {app_data.get('status', 'N/A')}")
                    
                    # Check if it has policies (needed for FirstLink)
                    policies = app_data.get('policies', [])
                    print(f"   Policies: {len(policies)}")
                    
                    # Check quotes
                    quotes = app_data.get('quotes', [])
                    print(f"   Quotes: {len(quotes)}")
                    
                    if policies:
                        print("   🎯 This application has policies - good for FirstLink testing!")
                    else:
                        print("   ⚠️  No policies found - may not trigger FirstLink quotes")
                    
                    return True
                else:
                    print(f"❌ Application {app_uid} not found (status: {response.status})")
                    return False
                    
        except Exception as e:
            print(f"❌ Error checking application: {e}")
            return False

def main():
    if len(sys.argv) < 3:
        print("Usage: python find_dev_applications.py <api_url> <auth_token>")
        print("Example: python find_dev_applications.py http://localhost:8001 'your-token'")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    
    async def run_search():
        app_uid = await find_applications(api_url, auth_token)
        
        if app_uid:
            print(f"\n🎯 Found application to test with: {app_uid}")
            print(f"\n✅ You can now run the race condition test:")
            print(f"python test_quote_renew.py {api_url} '{auth_token}' {app_uid} 3")
            
            # Test if this application actually exists and has the right data
            print(f"\n🔍 Checking application details...")
            await test_application_exists(api_url, auth_token, app_uid)
            
        else:
            print(f"\n❌ No applications found in DEV database.")
            print(f"💡 You may need to:")
            print(f"   1. Create a test application first")
            print(f"   2. Import some data from production")
            print(f"   3. Use a different database/environment")
    
    asyncio.run(run_search())

if __name__ == "__main__":
    main()