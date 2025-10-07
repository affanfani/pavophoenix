#!/usr/bin/env python3
"""
Simplified FirstLink race condition test using existing application data.

Usage:
python test_simple_race_condition.py <api_url> <auth_token> <application_uid> [concurrent_requests]
"""

import asyncio
import aiohttp
import json
from datetime import datetime
import sys

async def get_existing_application_data(session, api_url, auth_token, application_uid):
    """Get existing application data to use for updates"""
    headers = {}
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    try:
        async with session.get(
            f"{api_url}/api/v1/applications/{application_uid}",
            headers=headers
        ) as response:
            if response.status == 200:
                return await response.json()
    except Exception as e:
        print(f"Failed to get existing application data: {e}")
    
    return None

async def trigger_quote_update(session, api_url, auth_token, application_uid, request_num):
    """Trigger quote update using existing application data"""
    headers = {
        "Content-Type": "application/json"
    }
    
    # Add authorization header only if token provided
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    # Get existing application data first
    existing_data = await get_existing_application_data(session, api_url, auth_token, application_uid)
    
    if existing_data:
        # Use existing data but add a small change to trigger quote regeneration
        application_data = existing_data.copy()
        application_data["broker_email"] = f"test{request_num}@example.com"  # Small change to trigger update
        print(f"[Request {request_num}] Using existing application data with modified broker_email")
    else:
        # Fallback to minimal data
        application_data = {
            "uid": application_uid,
            "partner_uid": "part_2cbXhlKYZgOajZXhk9pP45kgokg",
            "agency_uid": "agcy_2xVHNPm2OldYOE827aHorylgnXr",
            "type": "Commercial",
            "insured": {
                "name": "Test Company",
                "addresses": {
                    "business": {
                        "street1": "123 Test St",
                        "city": "Test City",
                        "state": "CA",
                        "zip": "12345"
                    }
                },
                "contact": {
                    "phone": "555-1234",
                    "email": "test@example.com"
                }
            },
            "policies": []
        }
        print(f"[Request {request_num}] Using fallback minimal data")
    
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
            
            if response.status >= 400:
                text = await response.text()
                result["error"] = text[:500]  # Truncate long errors
            else:
                try:
                    response_data = await response.json()
                    result["response_summary"] = f"Success - got {len(str(response_data))} chars response"
                except:
                    result["response_summary"] = "Success - non-JSON response"
            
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
    print(f"\n🎯 Simplified FirstLink Race Condition Test")
    print("=" * 50)
    print(f"API URL: {api_url}")
    print(f"Application UID: {application_uid}")
    print(f"Concurrent requests: {concurrent_requests}")
    print(f"Strategy: Use existing application UID with minimal updates")
    print(f"Start time: {datetime.now().isoformat()}\n")
    
    async with aiohttp.ClientSession() as session:
        tasks = []
        for i in range(concurrent_requests):
            task = trigger_quote_update(session, api_url, auth_token, application_uid, i+1)
            tasks.append(task)
        
        print("🚀 Starting concurrent requests...")
        results = await asyncio.gather(*tasks)
        
        print("\n📊 Results Summary")
        print("=" * 30)
        for result in results:
            status = result.get('status', 'ERROR')
            duration = result.get('duration', 0)
            print(f"Request {result['request_num']}: Status {status} in {duration:.3f}s")
            if 'error' in result:
                print(f"  Error: {result['error'][:100]}...")
        
        # Analysis
        print(f"\n⏱️  Timing Analysis")
        print("=" * 20)
        if len(results) > 1:
            timestamps = [datetime.fromisoformat(r['timestamp']) for r in results]
            for i in range(1, len(timestamps)):
                delta = (timestamps[i] - timestamps[0]).total_seconds()
                print(f"Request {i+1} started {delta:.3f}s after Request 1")
        
        # Check for successful requests
        successful_requests = [r for r in results if r.get('status', 0) < 400]
        print(f"\n✅ Successful requests: {len(successful_requests)}/{len(results)}")
        
        if len(successful_requests) > 1:
            print("⚠️  Multiple successful requests detected!")
            print("   Check logs for [FIRSTLINK-TRACE-*] entries with same application_id")
        elif len(successful_requests) == 1:
            print("✅ Single successful request - normal behavior")
            print("   Try with higher concurrency or different data if no logs appear")
        else:
            print("❌ No successful requests")
            print("   Check validation errors and try different application data")

def main():
    if len(sys.argv) < 4:
        print("Usage: python test_simple_race_condition.py <api_url> <auth_token> <application_uid> [concurrent_requests]")
        print("Example: python test_simple_race_condition.py http://localhost:8001 'your-token' app_123 3")
        print("\nThis simplified test uses minimal data to trigger quote updates.")
        print("Monitor logs with: tail -f app.log | grep -E 'FIRSTLINK-TRACE|QUOTE-BATCH|APP-UPDATE'")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    application_uid = sys.argv[3]
    concurrent_requests = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    
    asyncio.run(simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests))
    
    print(f"\n📋 Next Steps:")
    print("1. Check logs for [FIRSTLINK-TRACE-*], [QUOTE-BATCH-*], [APP-UPDATE-*]")
    print("2. Look for duplicate entries with same application_id")
    print("3. Run: python analyze_firstlink_logs.py app.log")
    print("4. If no logs appear, try with higher concurrency (5, 10)")

if __name__ == "__main__":
    main()