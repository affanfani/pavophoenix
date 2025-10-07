#!/usr/bin/env python3
"""
Token Verification Script

This script tests if your token is valid for API access.

Usage:
python verify_token.py <api_url> <token>

Example:
python verify_token.py http://localhost:8001 "pC92TcHJC5lhMg-uIAEBeLFVtYNnBbCXd00xTO54Thg="
"""

import asyncio
import aiohttp
import json
import sys
from datetime import datetime

async def test_token_auth(api_url, token):
    """Test different authentication methods with the token"""
    
    print("🔐 Testing Token Authentication")
    print("=" * 40)
    print(f"API URL: {api_url}")
    print(f"Token: {token[:20]}{'...' if len(token) > 20 else ''}")
    print()
    
    # Test endpoints to try
    test_endpoints = [
        "/",                    # Root endpoint
        "/docs",               # Swagger docs
        "/api/v1/",            # API root
        "/api/v1/applications", # Application endpoint (might need specific method)
        "/health",             # Health check
        "/status",             # Status endpoint
    ]
    
    # Different auth header formats to try
    auth_formats = [
        ("Bearer", f"Bearer {token}"),
        ("API-Key", token),
        ("Authorization", f"Bearer {token}"),
        ("X-API-Key", token),
        ("Access-Token", token),
    ]
    
    async with aiohttp.ClientSession() as session:
        
        print("1️⃣ Testing without authentication:")
        for endpoint in test_endpoints:
            try:
                async with session.get(f"{api_url}{endpoint}") as response:
                    status = response.status
                    print(f"   {endpoint:20} -> {status} {'✅' if status < 400 else '❌'}")
                    if status == 200:
                        try:
                            content = await response.text()
                            if len(content) < 200:
                                print(f"      Response: {content[:100]}")
                        except:
                            pass
            except Exception as e:
                print(f"   {endpoint:20} -> Error: {str(e)[:50]}")
        
        print(f"\n2️⃣ Testing with Bearer token authentication:")
        
        headers = {"Authorization": f"Bearer {token}"}
        
        for endpoint in test_endpoints:
            try:
                async with session.get(f"{api_url}{endpoint}", headers=headers) as response:
                    status = response.status
                    print(f"   {endpoint:20} -> {status} {'✅' if status < 400 else '❌'}")
                    
                    if status == 401:
                        print("      🔒 Unauthorized - token might be invalid")
                    elif status == 403:
                        print("      🚫 Forbidden - token valid but no permission")
                    elif status == 200:
                        print("      ✅ Success - token is valid!")
                        try:
                            content = await response.text()
                            if len(content) < 200:
                                print(f"      Response: {content[:100]}")
                        except:
                            pass
                    elif status == 404:
                        print("      📍 Not found - endpoint doesn't exist")
                    elif status == 405:
                        print("      🚫 Method not allowed - try different HTTP method")
                        
            except Exception as e:
                print(f"   {endpoint:20} -> Error: {str(e)[:50]}")
        
        print(f"\n3️⃣ Testing different auth header formats:")
        
        for auth_name, auth_value in auth_formats:
            headers = {auth_name: auth_value}
            endpoint = "/api/v1/"
            
            try:
                async with session.get(f"{api_url}{endpoint}", headers=headers) as response:
                    status = response.status
                    print(f"   {auth_name:15} -> {status} {'✅' if status < 400 else '❌'}")
            except Exception as e:
                print(f"   {auth_name:15} -> Error: {str(e)[:30]}")
        
        print(f"\n4️⃣ Testing application endpoint with POST:")
        
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        test_data = {
            "uid": "test_app_uid",
            "type": "commercial",
            "agency_uid": "test_agency",
            "broker_email": "test@example.com"
        }
        
        try:
            async with session.put(f"{api_url}/api/v1/applications", 
                                  headers=headers, 
                                  json=test_data) as response:
                status = response.status
                print(f"   PUT /api/v1/applications -> {status}")
                
                if status == 401:
                    print("      🔒 Token is invalid or expired")
                elif status == 403:
                    print("      🚫 Token valid but insufficient permissions")
                elif status == 422:
                    print("      ✅ Token valid! (Validation error is expected with test data)")
                elif status == 200 or status == 201:
                    print("      ✅ Token valid and request successful!")
                else:
                    response_text = await response.text()
                    print(f"      Response ({status}): {response_text[:200]}")
                    
        except Exception as e:
            print(f"   PUT /api/v1/applications -> Error: {str(e)}")

def main():
    if len(sys.argv) < 3:
        print("Usage: python verify_token.py <api_url> <token>")
        print("Example: python verify_token.py http://localhost:8001 'your-token-here'")
        sys.exit(1)
    
    api_url = sys.argv[1].rstrip('/')  # Remove trailing slash
    token = sys.argv[2]
    
    print("🧪 API Token Verification Tool")
    print("============================")
    print("This will test your token against various endpoints to verify authentication.\n")
    
    asyncio.run(test_token_auth(api_url, token))
    
    print("\n" + "=" * 50)
    print("📋 Summary:")
    print("✅ = Token works for this endpoint")
    print("🔒 = Token invalid/expired") 
    print("🚫 = Token valid but no permission")
    print("📍 = Endpoint not found")
    print("❌ = Other error")
    print("\nIf you see ✅ or 🚫, your token format is correct!")

if __name__ == "__main__":
    main()