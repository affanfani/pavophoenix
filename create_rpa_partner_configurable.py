#!/usr/bin/env python3
"""
Script to create a new RPA test partner for OAuth authentication.
This version supports custom database and API endpoint configuration.
"""

import os
import sys
import argparse
from datetime import datetime
from contextlib import contextmanager

# Add the app directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.query import SoftDeleteQuery
from app.models.partner import Partner
from app.models.oauth.scope_level import ScopeLevel
from app.utils.strings import generate_uid, generate_client_secret, hash_string


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Create RPA test partner with configurable database and API endpoint'
    )
    
    # API endpoint argument
    parser.add_argument(
        '--api-url',
        default='https://sub.api.pavoinsure.com',
        help='API endpoint URL (default: https://sub.api.pavoinsure.com)'
    )
    
    # Database arguments
    parser.add_argument(
        '--db-host',
        required=True,
        help='Database host (e.g., prod-db.amazonaws.com)'
    )
    
    parser.add_argument(
        '--db-user',
        required=True,
        help='Database username'
    )
    
    parser.add_argument(
        '--db-pass',
        required=True,
        help='Database password'
    )
    
    parser.add_argument(
        '--db-port',
        default=3306,
        type=int,
        help='Database port (default: 3306)'
    )
    
    parser.add_argument(
        '--db-name',
        default='phoenix',
        help='Database name (default: phoenix)'
    )
    
    parser.add_argument(
        '--environment',
        default='staging',
        choices=['staging', 'production', 'development'],
        help='Environment name (default: staging)'
    )
    
    parser.add_argument(
        '--skip-confirmation',
        action='store_true',
        help='Skip production environment confirmation'
    )
    
    return parser.parse_args()


@contextmanager
def custom_session_scope(db_url):
    """Create a custom session scope with provided database URL."""
    engine = create_engine(db_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, query_cls=SoftDeleteQuery)
    
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Error during database operation: {e}")
        raise
    finally:
        session.close()


def confirm_production():
    """Ask for confirmation when targeting production environment."""
    print("\n⚠️  WARNING: You are about to create a partner in PRODUCTION!")
    print("This will create a real partner in the production database.")
    response = input("Are you sure you want to continue? (type 'yes' to confirm): ")
    return response.lower() == 'yes'


def create_rpa_test_partner(args):
    """Create a new test partner specifically for RPA/cron job authentication."""
    
    # Construct database URL
    db_url = f"mysql+mysqldb://{args.db_user}:{args.db_pass}@{args.db_host}:{args.db_port}/{args.db_name}"
    
    print(f"🤖 Creating RPA Test Partner for {args.environment.upper()} environment...")
    print(f"📍 API Endpoint: {args.api_url}")
    print(f"🗄️  Database: {args.db_host}:{args.db_port}/{args.db_name}")
    print("=" * 50)
    
    # Production confirmation
    if args.environment == 'production' and not args.skip_confirmation:
        if not confirm_production():
            print("❌ Operation cancelled.")
            return None
    
    # Step 1: Generate partner data
    partner_uid = generate_uid("part")
    plaintext_secret = generate_client_secret(24)  # Generate a 24-byte secret
    hashed_secret = hash_string(plaintext_secret)
    
    # Add environment to partner name
    partner_name = f"RPA Test Client - {args.environment.capitalize()}"
    short_name = f"RPA_{args.environment.upper()[:4]}"
    
    partner_data = {
        "partner_uid": partner_uid,
        "name": partner_name,
        "short_name": short_name,
        "client_secret": hashed_secret,
        "scope_level_id": 1  # Pavo Portal level with *:api access
    }
    
    print(f"Generated Partner UID: {partner_uid}")
    print(f"Generated Client Secret: {plaintext_secret}")
    print(f"Hashed Secret: {hashed_secret}")
    print()
    
    # Step 2: Insert into database
    try:
        with custom_session_scope(db_url) as db_session:
            # Verify scope levels exist
            scope_level = db_session.query(ScopeLevel).filter(
                ScopeLevel.id == 1
            ).first()
            
            if not scope_level:
                print("❌ Scope level 1 not found in database!")
                print("Please ensure scope_levels table is seeded.")
                return None
            
            # Check if partner already exists (unlikely with random UID, but safe)
            existing_partner = db_session.query(Partner).filter(
                Partner.partner_uid == partner_uid
            ).first()
            
            if existing_partner:
                print(f"❌ Partner already exists: {partner_uid}")
                return None
            
            # Create new partner
            new_partner = Partner(
                partner_uid=partner_data["partner_uid"],
                name=partner_data["name"],
                short_name=partner_data["short_name"],
                client_secret=partner_data["client_secret"],
                scope_level_id=partner_data["scope_level_id"]
            )
            
            db_session.add(new_partner)
            db_session.commit()
            
            print(f"✅ Partner created successfully!")
            print()
            
    except Exception as e:
        print(f"❌ Error creating partner: {e}")
        import traceback
        traceback.print_exc()
        return None
    
    # Step 3: Display usage instructions with correct API URL and scope format
    print("🚀 Test OAuth Token Request:")
    print("-" * 30)
    print(f"""curl -X 'POST' \\
  '{args.api_url}/api/v1/oauth/token/' \\
  -H 'accept: application/json' \\
  -H 'Content-Type: application/json' \\
  -d '{{
  "client_id": "{partner_uid}",
  "client_secret": "{plaintext_secret}",
  "grant_type": "access_token",
  "scope": "*:api"
}}'""")
    
    print()
    print("📋 Credentials Summary:")
    print("-" * 20)
    print(f"Environment: {args.environment.upper()}")
    print(f"Client ID: {partner_uid}")
    print(f"Client Secret: {plaintext_secret}")
    print(f"Scope Level: 1 (Pavo Portal - *:api *:embed *:internal)")
    print()
    
    print("🔍 Next Steps:")
    print("1. Run the curl command above to get a bearer token")
    print("2. Use the bearer token to test: GET /api/v1/rpa/accounts")
    print("3. Verify only FinancePro providers (agile, capital, stetson, siuprem) are returned")
    
    # Step 4: Create test script
    create_test_script(args, partner_uid, plaintext_secret)
    
    return {
        "client_id": partner_uid,
        "client_secret": plaintext_secret,
        "partner_data": partner_data
    }


def create_test_script(args, client_id, client_secret):
    """Create a test script for the newly created partner."""
    script_name = f"test_rpa_{args.environment}.sh"
    
    script_content = f"""#!/bin/bash

# Test RPA Partner Authentication on {args.environment.upper()} API
# Created RPA Partner Credentials
CLIENT_ID="{client_id}"
CLIENT_SECRET="{client_secret}"
API_URL="{args.api_url}"

echo "🔐 Testing RPA Partner Authentication on {args.environment.upper()} API"
echo "======================================================="
echo "API Endpoint: $API_URL"
echo ""

# Step 1: Get OAuth Token
echo "1️⃣  Getting OAuth token..."
echo ""

RESPONSE=$(curl -s -X 'POST' \\
  "$API_URL/api/v1/oauth/token/" \\
  -H 'accept: application/json' \\
  -H 'Content-Type: application/json' \\
  -d '{{
  "client_id": "'$CLIENT_ID'",
  "client_secret": "'$CLIENT_SECRET'",
  "grant_type": "access_token",
  "scope": "*:api"
}}')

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

curl -X 'GET' \\
  "$API_URL/api/v1/rpa/accounts" \\
  -H 'accept: application/json' \\
  -H "Authorization: Bearer $ACCESS_TOKEN" | jq '.'

echo ""
echo "✅ Test completed!"
"""
    
    with open(script_name, 'w') as f:
        f.write(script_content)
    
    os.chmod(script_name, 0o755)
    print(f"\n📝 Test script created: {script_name}")
    print(f"   Run it with: ./{script_name}")


def verify_partner_creation(args, partner_uid):
    """Verify the partner was created successfully in the database."""
    
    db_url = f"mysql+mysqldb://{args.db_user}:{args.db_pass}@{args.db_host}:{args.db_port}/{args.db_name}"
    
    print(f"🔍 Verifying partner creation: {partner_uid}")
    
    try:
        with custom_session_scope(db_url) as db_session:
            partner = db_session.query(Partner).filter(
                Partner.partner_uid == partner_uid
            ).first()
            
            if partner:
                print(f"✅ Partner found in database:")
                print(f"   Name: {partner.name}")
                print(f"   Short Name: {partner.short_name}")
                print(f"   Scope Level ID: {partner.scope_level_id}")
                print(f"   Created At: {partner.created_at}")
                return True
            else:
                print(f"❌ Partner not found in database")
                return False
                
    except Exception as e:
        print(f"❌ Error verifying partner: {e}")
        return False


if __name__ == "__main__":
    try:
        # Parse command line arguments
        args = parse_arguments()
        
        # Create the partner
        result = create_rpa_test_partner(args)
        
        if result:
            # Verify it was created
            print("\n" + "=" * 50)
            verify_partner_creation(args, result["client_id"])
            
    except KeyboardInterrupt:
        print("\n❌ Operation cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"💥 Critical error: {e}")
        sys.exit(1)