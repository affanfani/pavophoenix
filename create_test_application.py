#!/usr/bin/env python3
"""
Create a minimal test application in DEV database for race condition testing.

Usage:
python create_test_application.py <api_url> <auth_token>
"""

import asyncio
import aiohttp
import json
import sys
import uuid
from datetime import datetime

async def create_test_application(api_url, auth_token):
    """Create a minimal test application"""
    
    headers = {
        "Content-Type": "application/json"
    }
    
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    # Generate unique test UIDs
    test_app_uid = f"test_app_{str(uuid.uuid4())[:8]}"
    test_insured_uid = f"test_insured_{str(uuid.uuid4())[:8]}"
    test_policy_uid = f"test_policy_{str(uuid.uuid4())[:8]}"
    
    # Minimal application data that should pass validation
    application_data = {
        "uid": test_app_uid,
        "type": "Commercial",
        "partnerUid": "test_partner_uid",
        "agency_uid": "test_agency_uid",
        "broker_email": "test@broker.com",
        "policies": [
            {
                "uid": test_policy_uid,
                "line_of_business_uid": "test_lob_uid",
                "carrier_uid": "test_carrier_uid",
                "premium": 1000.00,
                "policy_number": f"TEST-{str(uuid.uuid4())[:8]}",
                "effective_date": "2025-01-01",
                "expiration_date": "2025-12-31",
                "policy_term": 12,
                "intermediary_uid": "test_intermediary_uid"
            }
        ],
        "insured": {
            "uid": test_insured_uid,
            "name": "Test Insurance Company",
            "addresses": {
                "address1": "123 Test Street",
                "city": "Test City",
                "state": "CA",
                "zip": "90210",
                "country": "US",
                "address_type": "business",
                "business": {
                    "address1": "123 Test Street",
                    "city": "Test City",
                    "state": "CA",
                    "zip": "90210",
                    "country": "US"
                }
            },
            "contact": {
                "name": "Test Contact Person",
                "email": "test@company.com",
                "phone": "555-1234"
            }
        }
    }
    
    print("🏗️  Creating Test Application for Race Condition Testing")
    print("=" * 60)
    print(f"Application UID: {test_app_uid}")
    print(f"Insured UID: {test_insured_uid}")
    print(f"Policy UID: {test_policy_uid}")
    
    async with aiohttp.ClientSession() as session:
        try:
            print(f"\n📤 Sending POST request to create application...")
            
            # Try POST first (for new applications)
            async with session.post(
                f"{api_url}/api/v1/applications",
                headers=headers,
                json=application_data
            ) as response:
                
                if response.status in [200, 201]:
                    result = await response.json()
                    print(f"✅ Application created successfully!")
                    print(f"   Status: {response.status}")
                    print(f"   Response UID: {result.get('uid', 'N/A')}")
                    return result.get('uid', test_app_uid)
                    
                elif response.status == 422:
                    error_text = await response.text()
                    print(f"❌ Validation error (422):")
                    
                    try:
                        error_data = json.loads(error_text)
                        for detail in error_data.get('detail', []):
                            loc = " -> ".join(str(x) for x in detail.get('loc', []))
                            msg = detail.get('msg', '')
                            print(f"   {loc}: {msg}")
                    except:
                        print(f"   {error_text[:500]}")
                    
                    return None
                    
                else:
                    error_text = await response.text()
                    print(f"❌ Failed with status {response.status}:")
                    print(f"   {error_text[:300]}")
                    return None
                    
        except Exception as e:
            print(f"❌ Error creating application: {e}")
            return None

def main():
    if len(sys.argv) < 3:
        print("Usage: python create_test_application.py <api_url> <auth_token>")
        print("Example: python create_test_application.py http://localhost:8001 'your-token'")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    
    async def run_creation():
        app_uid = await create_test_application(api_url, auth_token)
        
        if app_uid:
            print(f"\n🎯 Test application created: {app_uid}")
            print(f"\n✅ You can now run the race condition test:")
            print(f"python test_quote_renew.py {api_url} '{auth_token}' {app_uid} 3")
            print(f"\n📊 Or the simple race condition test:")
            print(f"python test_simple_race_condition.py {api_url} '{auth_token}' {app_uid} 3")
        else:
            print(f"\n❌ Failed to create test application.")
            print(f"💡 Check the validation errors above and adjust the data structure.")
    
    asyncio.run(run_creation())

if __name__ == "__main__":
    main()