#!/usr/bin/env python3
"""
Script to create a new RPA test partner for OAuth authentication.
This will generate a partner with known credentials to test the RPA endpoints.
"""

import os
import sys
from datetime import datetime

# Add the app directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from app.db.database import session_scope_context
from app.models.partner import Partner
from app.utils.strings import generate_uid, generate_client_secret, hash_string


def create_rpa_test_partner():
    """Create a new test partner specifically for RPA/cron job authentication."""
    
    print("🤖 Creating RPA Test Partner...")
    print("=" * 50)
    
    # Step 1: Generate partner data
    partner_uid = generate_uid("part")
    plaintext_secret = generate_client_secret(24)  # Generate a 24-byte secret
    hashed_secret = hash_string(plaintext_secret)
    
    partner_data = {
        "partner_uid": partner_uid,
        "name": "RPA Test Client",
        "short_name": "RPA_TEST_NEW",
        "client_secret": hashed_secret,
        "scope_level_id": 1  # Pavo Portal level with *:api access
    }
    
    print(f"Generated Partner UID: {partner_uid}")
    print(f"Generated Client Secret: {plaintext_secret}")
    print(f"Hashed Secret: {hashed_secret}")
    print()
    
    # Step 2: Insert into database
    try:
        with session_scope_context() as db_session:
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
        return None
    
    # Step 3: Display usage instructions
    print("🚀 Test OAuth Token Request:")
    print("-" * 30)
    print(f"""curl -X 'POST' \\
  'https://sub.api.pavoinsure.com/api/v1/oauth/token/' \\
  -H 'accept: application/json' \\
  -H 'Content-Type: application/json' \\
  -d '{{
  "client_id": "{partner_uid}",
  "client_secret": "{plaintext_secret}",
  "grant_type": "access_token",
  "scope": "get:accounts,*:api"
}}'""")
    
    print()
    print("📋 Credentials Summary:")
    print("-" * 20)
    print(f"Client ID: {partner_uid}")
    print(f"Client Secret: {plaintext_secret}")
    print(f"Scope Level: 1 (Pavo Portal - *:api *:embed *:internal)")
    print()
    
    print("🔍 Next Steps:")
    print("1. Run the curl command above to get a bearer token")
    print("2. Use the bearer token to test: GET /api/v1/rpa/accounts")
    print("3. Verify only FinancePro providers (agile, capital, stetson, siuprem) are returned")
    
    return {
        "client_id": partner_uid,
        "client_secret": plaintext_secret,
        "partner_data": partner_data
    }


def verify_partner_creation(partner_uid):
    """Verify the partner was created successfully in the database."""
    
    print(f"🔍 Verifying partner creation: {partner_uid}")
    
    try:
        with session_scope_context() as db_session:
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
        # Create the partner
        result = create_rpa_test_partner()
        
        if result:
            # Verify it was created
            print("\n" + "=" * 50)
            verify_partner_creation(result["client_id"])
            
    except Exception as e:
        print(f"💥 Critical error: {e}")
        sys.exit(1)
