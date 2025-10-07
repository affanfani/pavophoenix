#!/bin/bash

# Test RPA Partner Authentication on PRODUCTION API
# Created RPA Partner Credentials
CLIENT_ID="part_31ThPVPlV3t6rVY0sPToJIkDBwK"
CLIENT_SECRET="gpZRkCia_w5sCGpKl2u1h5--pDXsLzlc"
API_URL="https://api.pavoinsure.com"

echo "🔐 Testing RPA Partner Authentication on PRODUCTION API"
echo "======================================================="
echo "API Endpoint: $API_URL"
echo ""

# Step 1: Get OAuth Token
echo "1️⃣  Getting OAuth token..."
echo ""

RESPONSE=$(curl -s -X 'POST' \
  "$API_URL/api/v1/oauth/token/" \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
  "client_id": "'$CLIENT_ID'",
  "client_secret": "'$CLIENT_SECRET'",
  "grant_type": "access_token",
  "scope": "*:api"
}')

echo "Response: $RESPONSE"
echo ""

# Extract access token using grep and sed
ACCESS_TOKEN=$(echo $RESPONSE | grep -o '"accessToken":"[^"]*' | sed 's/"accessToken":"//')

if [ -z "$ACCESS_TOKEN" ]; then
    echo "❌ Failed to get access token"
    exit 1
fi

echo "✅ Access Token: $ACCESS_TOKEN"
echo ""

# Step 2: Test RPA Accounts Endpoint
echo "2️⃣  Testing RPA accounts endpoint..."
echo ""

curl -X 'GET' \
  "$API_URL/api/v1/rpa/accounts" \
  -H 'accept: application/json' \
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq '.'

echo ""
echo "✅ Test completed!"
