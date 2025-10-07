#!/usr/bin/env python3
"""
Test script to simulate FirstLink race condition by making concurrent application update requests.

Usage:
python test_firstlink_race_condition.py <api_url> <auth_token> <application_uid> [concurrent_requests]

Example:
python test_firstlink_race_condition.py http://localhost:8001 your-token app_2zbe3vxMkKzFaWRmWyaN4iseMFQ 3
"""

import asyncio
import aiohttp
import json
from datetime import datetime
import sys

async def create_application_quotes(session, api_url, auth_token, application_uid, request_num):
    """Simulate quote creation request"""
    headers = {
        "Content-Type": "application/json"
    }
    
    # Add authorization header only if token provided
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    # Updated application data structure based on validation errors
    application_data = {
        "uid": application_uid,
        "type": "Commercial",  # Changed to match expected literal: 'Commercial' or 'Personal'
        "partnerUid": "partner_test_uid",  # Added required partnerUid field
        "agency_uid": "agency_test",
        "broker_email": "test@example.com",
        "policies": [
            {
                "uid": "policy_test_uid",
                "line_of_business_uid": "lob_test_uid",
                "carrier_uid": "carrier_test_uid",
                "premium": 1000.00,
                "policy_number": "TEST-001",
                "effective_date": "2025-01-01",
                "expiration_date": "2025-12-31",
                "policy_term": 12
            }
        ],
        "insured": {
            "uid": "insured_test",
            "name": "Test Company",
            "addresses": {  # Changed from array to single object
                "address1": "123 Test St",
                "city": "Test City", 
                "state": "CA",
                "zip": "90210",
                "country": "US",
                "address_type": "business"
            },
            "contact": {
                "name": "Test Contact Person",  # Added required name field
                "email": "test@company.com",
                "phone": "555-1234"
            }
        }
    }
    
    start_time = datetime.now()
    print(f"[Request {request_num}] Starting at {start_time.isoformat()}")
    
    try:
        async with session.put(
            f"{api_url}/api/v1/applications",
            headers=headers,
            json=application_data
        ) as response:
            duration = (datetime.now() - start_time).total_seconds()
            result = {
                "request_num": request_num,
                "timestamp": start_time.isoformat(),
                "status": response.status,
                "duration": duration
            }
            
            if response.status != 200:
                text = await response.text()
                result["error"] = text
            else:
                # Try to get response data
                try:
                    response_data = await response.json()
                    result["response"] = response_data
                except:
                    result["response"] = await response.text()
            
            print(f"[Request {request_num}] Completed in {duration:.3f}s with status {response.status}")
            return result
            
    except Exception as e:
        print(f"[Request {request_num}] Failed with error: {str(e)}")
        return {
            "request_num": request_num,
            "timestamp": start_time.isoformat(),
            "error": str(e),
            "duration": (datetime.now() - start_time).total_seconds()
        }

async def simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests=3):
    """Simulate multiple concurrent requests"""
    print(f"\n=== Testing FirstLink Race Condition ===")
    print(f"API URL: {api_url}")
    print(f"Application UID: {application_uid}")
    print(f"Concurrent requests: {concurrent_requests}")
    print(f"Start time: {datetime.now().isoformat()}\n")
    
    async with aiohttp.ClientSession() as session:
        tasks = []
        for i in range(concurrent_requests):
            task = create_application_quotes(session, api_url, auth_token, application_uid, i+1)
            tasks.append(task)
        
        print("Starting concurrent requests...")
        results = await asyncio.gather(*tasks)
        
        print("\n=== Results Summary ===")
        for result in results:
            print(json.dumps(result, indent=2))
        
        # Analysis
        print("\n=== Timing Analysis ===")
        if len(results) > 1:
            timestamps = [datetime.fromisoformat(r['timestamp']) for r in results]
            for i in range(1, len(timestamps)):
                delta = (timestamps[i] - timestamps[0]).total_seconds()
                print(f"Request {i+1} started {delta:.3f}s after Request 1")
        
        # Check for successful requests
        successful_requests = [r for r in results if r.get('status') == 200]
        print(f"\nSuccessful requests: {len(successful_requests)}/{len(results)}")
        
        if len(successful_requests) > 1:
            print("⚠️  Multiple successful requests detected - potential race condition!")
        elif len(successful_requests) == 1:
            print("✅ Only one successful request - normal behavior")
        else:
            print("❌ No successful requests - check API configuration")

def main():
    if len(sys.argv) < 4:
        print("Usage: python test_firstlink_race_condition.py <api_url> <auth_token> <application_uid> [concurrent_requests]")
        print("Example: python test_firstlink_race_condition.py http://localhost:8001 your-token app_123 3")
        print("\nNote: Make sure to:")
        print("1. Start your FastAPI server locally")
        print("2. Have valid auth token from your system")
        print("3. Use an existing application UID or adjust the application_data structure")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    application_uid = sys.argv[3]
    concurrent_requests = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    
    print("🚀 FirstLink Race Condition Test")
    print("================================")
    print("This test will:")
    print("1. Make multiple concurrent application update requests")
    print("2. Monitor for duplicate FirstLink API calls in logs")
    print("3. Analyze timing patterns")
    print("\nMake sure to monitor logs with:")
    print("tail -f app.log | grep -E 'FIRSTLINK-TRACE|QUOTE-BATCH|APP-UPDATE'")
    print()
    
    asyncio.run(simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests))
    
    print("\n📋 Next Steps:")
    print("1. Check your application logs for [FIRSTLINK-TRACE-*] entries")
    print("2. Look for multiple entries with the same application_id")
    print("3. Run the log analysis script: python analyze_firstlink_logs.py app.log")

if __name__ == "__main__":
    main()