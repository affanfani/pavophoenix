#!/usr/bin/env python3
"""
Test FirstLink race condition by triggering quote renewal on existing application.

Usage:
python test_quote_renew.py <api_url> <auth_token> <application_uid> [concurrent_requests]
"""

import asyncio
import aiohttp
import json
from datetime import datetime
import sys

async def trigger_quote_renewal(session, api_url, auth_token, application_uid, request_num):
    """Try to trigger quote renewal which should create FirstLink requests"""
    headers = {
        "Content-Type": "application/json"
    }
    
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    start_time = datetime.now()
    print(f"[Request {request_num}] Starting quote renewal at {start_time.isoformat()}")
    
    # Try the renew-quote endpoint
    try:
        # Data for quote renewal
        renewal_data = {
            "provider_short_name": "FIRSTLink"
        }
        
        async with session.post(
            f"{api_url}/api/v1/applications/{application_uid}/renew-quote",
            headers=headers,
            json=renewal_data
        ) as response:
            duration = (datetime.now() - start_time).total_seconds()
            result = {
                "request_num": request_num,
                "timestamp": start_time.isoformat(),
                "status": response.status,
                "duration": duration,
                "endpoint": "renew-quote"
            }
            
            if response.status >= 400:
                text = await response.text()
                result["error"] = text[:200]
            else:
                try:
                    response_data = await response.json()
                    result["response"] = "Success"
                except:
                    result["response"] = "Success (non-JSON)"
            
            print(f"[Request {request_num}] Renew-quote completed in {duration:.3f}s with status {response.status}")
            return result
            
    except Exception as e:
        print(f"[Request {request_num}] Renew-quote failed: {str(e)}")
        return {
            "request_num": request_num,
            "timestamp": start_time.isoformat(),
            "error": str(e),
            "duration": (datetime.now() - start_time).total_seconds(),
            "endpoint": "renew-quote"
        }

async def trigger_quote_send(session, api_url, auth_token, application_uid, request_num):
    """Try to trigger quote sending which might regenerate quotes"""
    headers = {
        "Content-Type": "application/json"
    }
    
    if auth_token and auth_token.lower() != "none":
        headers["Authorization"] = f"Bearer {auth_token}"
    
    start_time = datetime.now()
    print(f"[Request {request_num}] Starting quote send at {start_time.isoformat()}")
    
    try:
        # Data for sending quotes
        send_data = {
            "email": "test@example.com"
        }
        
        async with session.post(
            f"{api_url}/api/v1/applications/{application_uid}/sendquotes",
            headers=headers,
            json=send_data
        ) as response:
            duration = (datetime.now() - start_time).total_seconds()
            result = {
                "request_num": request_num,
                "timestamp": start_time.isoformat(),
                "status": response.status,
                "duration": duration,
                "endpoint": "sendquotes"
            }
            
            if response.status >= 400:
                text = await response.text()
                result["error"] = text[:200]
            else:
                result["response"] = "Success"
            
            print(f"[Request {request_num}] Sendquotes completed in {duration:.3f}s with status {response.status}")
            return result
            
    except Exception as e:
        print(f"[Request {request_num}] Sendquotes failed: {str(e)}")
        return {
            "request_num": request_num,
            "timestamp": start_time.isoformat(),
            "error": str(e),
            "duration": (datetime.now() - start_time).total_seconds(),
            "endpoint": "sendquotes"
        }

async def simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests=3):
    """Test multiple endpoints that might trigger quote creation"""
    print(f"\n🎯 FirstLink Quote Renewal Race Condition Test")
    print("=" * 55)
    print(f"API URL: {api_url}")
    print(f"Application UID: {application_uid}")
    print(f"Concurrent requests: {concurrent_requests}")
    print(f"Strategy: Use existing endpoints that trigger quote operations")
    print(f"Start time: {datetime.now().isoformat()}\n")
    
    async with aiohttp.ClientSession() as session:
        # Test both renewal and send quote endpoints
        tasks = []
        
        # Half the requests go to renew-quote
        for i in range(concurrent_requests // 2 + 1):
            task = trigger_quote_renewal(session, api_url, auth_token, application_uid, f"R{i+1}")
            tasks.append(task)
        
        # Half go to sendquotes  
        for i in range(concurrent_requests // 2):
            task = trigger_quote_send(session, api_url, auth_token, application_uid, f"S{i+1}")
            tasks.append(task)
        
        print(f"🚀 Starting {len(tasks)} concurrent requests...")
        results = await asyncio.gather(*tasks)
        
        print(f"\n📊 Results Summary")
        print("=" * 30)
        
        for result in results:
            status = result.get('status', 'ERROR')
            duration = result.get('duration', 0)
            endpoint = result.get('endpoint', 'unknown')
            req_num = result['request_num']
            
            print(f"Request {req_num} ({endpoint}): Status {status} in {duration:.3f}s")
            if 'error' in result and status != 404:
                print(f"  Error: {result['error'][:100]}")
        
        # Analysis
        print(f"\n⏱️  Timing Analysis")
        print("=" * 20)
        if len(results) > 1:
            timestamps = [datetime.fromisoformat(r['timestamp']) for r in results]
            for i in range(1, len(timestamps)):
                delta = (timestamps[i] - timestamps[0]).total_seconds()
                print(f"Request {results[i]['request_num']} started {delta:.3f}s after first request")
        
        # Check for successful requests
        successful_requests = [r for r in results if r.get('status', 0) < 400]
        print(f"\n✅ Successful requests: {len(successful_requests)}/{len(results)}")
        
        if len(successful_requests) > 0:
            print("🎯 Some requests succeeded!")
            print("   Check logs for [FIRSTLINK-TRACE-*] entries")
        else:
            print("❌ No successful requests")
            print("   Application might not exist or endpoints require different data")

def main():
    if len(sys.argv) < 4:
        print("Usage: python test_quote_renew.py <api_url> <auth_token> <application_uid> [concurrent_requests]")
        print("Example: python test_quote_renew.py http://localhost:8001 'token' app_123 4")
        print("\nThis test uses quote-related endpoints to trigger FirstLink requests.")
        sys.exit(1)
    
    api_url = sys.argv[1]
    auth_token = sys.argv[2]
    application_uid = sys.argv[3]
    concurrent_requests = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    
    asyncio.run(simulate_race_condition(api_url, auth_token, application_uid, concurrent_requests))
    
    print(f"\n📋 Next Steps:")
    print("1. Monitor logs: tail -f app.log | grep -E 'FIRSTLINK-TRACE|QUOTE-BATCH|APP-UPDATE'")
    print("2. Look for duplicate FirstLink requests with same application_id")
    print("3. Run analysis: python analyze_firstlink_logs.py app.log")

if __name__ == "__main__":
    main()