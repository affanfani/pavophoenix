import json
import requests
from sqlalchemy import create_engine, text
from datetime import datetime
import time
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET
import sys

# ============================
# CONFIGURATION
# ============================

# Database Configuration
DB_HOST = "prod-phoenix-mysql-cluster-instance1.ccfpcrtccoiu.us-east-1.rds.amazonaws.com"
DB_NAME = "phoenix"
DB_USER = "hassn_pavo_prod"
DB_PASS = "kP9#mN2$vL5@jR8xQ"
DB_PASSWORD = quote_plus(DB_PASS)

# FIRST API Configuration
FIRSTLINK_URL = "https://pbs.first-quotes.com/ExternalServices/WS/Common/AccountServices.svc/REST/PBSAPI"
FIRSTLINK_USERNAME = "DieselIntegration"
FIRSTLINK_PASSWORD = "hxn_kfa2FWY4dxh4hwy"
FIRSTLINK_PORTFOLIO_CODE = "900"
FIRSTLINK_USER_TYPE = "Entity"

# Provider UID
PROVIDER_UID = "prov_2oCrYhrD7UEqKb5DfYWFwXpchqJ"

# ============================
# CREATE XML REQUEST
# ============================

def create_update_request(account_number, policies):
    """Create XML request for UpdatePolicyNumbers"""
    
    xml_request = f"""<?xml version="1.0"?>
<Request>
  <Authentication>
    <UserName>{FIRSTLINK_USERNAME}</UserName>
    <Password>{FIRSTLINK_PASSWORD}</Password>
    <PortfolioCode>{FIRSTLINK_PORTFOLIO_CODE}</PortfolioCode>
    <UserType>{FIRSTLINK_USER_TYPE}</UserType>
  </Authentication>
  <Action>UpdatePolicyNumbers</Action>
  <Data>
    <AccountNumber>{account_number}</AccountNumber>
    <Policies>"""
    
    for policy in policies:
        xml_request += f"""
      <Policy>
        <New_Policy_Number>{policy['New_Policy_Number']}</New_Policy_Number>
        <Matching_Premium>{policy['Matching_Premium']:.2f}</Matching_Premium>
        <Matching_Coverage>{policy['Matching_Coverage']}</Matching_Coverage>
      </Policy>"""
    
    xml_request += """
    </Policies>
  </Data>
</Request>"""
    
    return xml_request

# ============================
# CALL API
# ============================

def call_update_api(account_number, policies):
    """Call UpdatePolicyNumbers API"""
    
    xml_request = create_update_request(account_number, policies)
    
    # Debug: Print request (optional - remove in production)
    if __debug__:
        print("\n" + "="*60)
        print("API REQUEST:")
        print("="*60)
        print(xml_request)
        print("="*60)
    
    headers = {"Content-Type": "text/plain"}
    
    try:
        print(f"Calling API for account {account_number}...")
        response = requests.post(
            FIRSTLINK_URL,
            data=xml_request,
            headers=headers,
            timeout=30
        )
        
        print(f"Response Status: {response.status_code}")
        
        # Parse response
        if response.status_code == 200:
            # Try to parse as JSON first
            try:
                result = json.loads(response.text)
                return result
            except json.JSONDecodeError:
                # Parse as XML
                root = ET.fromstring(response.text)
                
                result = {
                    "AccountNumber": "",
                    "IsSuccessful": False,
                    "Data": "",
                    "Errors": []
                }
                
                # Extract fields
                is_successful = root.find('IsSuccessful')
                if is_successful is not None:
                    result["IsSuccessful"] = is_successful.text.lower() == 'true'
                
                data = root.find('Data')
                if data is not None:
                    result["Data"] = data.text
                
                errors = root.find('Errors')
                if errors is not None:
                    for error in errors.findall('Error'):
                        result["Errors"].append(error.text)
                
                # Debug: Print response (optional - remove in production)
                if __debug__:
                    print("API RESPONSE:")
                    print(json.dumps(result, indent=2))
                    print("="*60)
                
                return result
        
        return {
            "AccountNumber": "",
            "IsSuccessful": False,
            "Data": "",
            "Errors": [f"HTTP Error {response.status_code}"]
        }
        
    except Exception as e:
        print(f"API call error: {e}")
        return {
            "AccountNumber": "",
            "IsSuccessful": False,
            "Data": "",
            "Errors": [str(e)]
        }

# ============================
# GET PROVIDER COVERAGE MAPPING FROM DATABASE
# ============================

def get_provider_coverage_mapping(provider_uid):
    """Get coverage code mapping for specific provider from database"""
    try:
        db_url = f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
        engine = create_engine(db_url)
        connection = engine.connect()
        
        sql = text("""
            SELECT 
                lob.name AS original_coverage_name,
                plob.name AS provider_coverage_code
            FROM phoenix.provider_lines_of_business plob
            JOIN phoenix.lines_of_business lob ON lob.line_of_business_uid = plob.line_of_business_uid
            WHERE plob.provider_uid = :provider_uid
            ORDER BY lob.name;
        """)
        
        rows = connection.execute(sql, {"provider_uid": provider_uid}).mappings().all()
        connection.close()
        
        # Create mapping dictionary
        coverage_mapping = {}
        for row in rows:
            original_name = row["original_coverage_name"]
            provider_code = row["provider_coverage_code"]
            coverage_mapping[original_name.strip().lower()] = provider_code.strip()
        
        print(f"✓ Loaded {len(coverage_mapping)} coverage mappings for provider {provider_uid}")
        return coverage_mapping
        
    except Exception as e:
        print(f"❌ Database error loading coverage mapping: {e}")
        return {}

# ============================
# MAP COVERAGE CODE USING DATABASE MAPPING
# ============================

def map_coverage_code(original_code, provider_mapping):
    """Map coverage code using provider-specific mapping from database"""
    
    # Handle empty input
    if not original_code:
        return "OTHR"  # Changed from "OTHER" to "OTHR"
    
    original_code_str = str(original_code).strip()
    original_code_lower = original_code_str.lower()
    
    # Try exact match first
    if original_code_lower in provider_mapping:
        mapped_code = provider_mapping[original_code_lower]
        return mapped_code
    
    # Try partial match (in case there are minor variations)
    for original_key, provider_code in provider_mapping.items():
        if original_key in original_code_lower:
            mapped_code = provider_code
            return mapped_code
    
    # No match found - use "OTHR" (changed from "OTHER")
    return "OTHR"

# ============================
# GET POLICIES FROM DATABASE
# ============================

def get_policies_from_db(provider_uid):
    """Get all policies that need updating for specific provider"""
    try:
        db_url = f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}"
        engine = create_engine(db_url)
        connection = engine.connect()
        
        sql = text("""
            SELECT 
                p.policy_number,
                p.premium,
                lob.name AS coverage_code,
                JSON_UNQUOTE(
                    JSON_EXTRACT(REPLACE(q.external_identifiers, "'", '"'), '$.AccountNumber')
                ) AS account_number,
                lob.line_of_business_uid
            FROM phoenix.policies p
            JOIN phoenix.applications a ON a.id = p.application_id
            JOIN phoenix.quotes q ON q.application_id = a.id
            JOIN phoenix.lines_of_business lob ON lob.line_of_business_uid = p.line_of_business_uid
            WHERE 
                p.policy_number IS NOT NULL
                AND p.policy_number != 'TBD'
                AND q.provider_uid = :provider_uid
                AND q.status = 'accepted'
                AND JSON_UNQUOTE(
                    JSON_EXTRACT(REPLACE(q.external_identifiers, "'", '"'), '$.AccountNumber')
                ) IS NOT NULL
            ORDER BY account_number, policy_number;
        """)
        
        rows = connection.execute(sql, {"provider_uid": provider_uid}).mappings().all()
        connection.close()
        
        return rows
        
    except Exception as e:
        print(f"Database error: {e}")
        return []

# ============================
# MAIN SCRIPT
# ============================

def main():
    print("=" * 80)
    print("FIRSTLINK POLICY NUMBER UPDATE SCRIPT")
    print("=" * 80)
    print(f"Using credentials: {FIRSTLINK_USERNAME}")
    print(f"Provider UID: {PROVIDER_UID}")
    print(f"API URL: {FIRSTLINK_URL}")
    print("=" * 80)
    
    # First, load provider-specific coverage mapping
    print("\n📋 Loading provider coverage mapping from database...")
    provider_mapping = get_provider_coverage_mapping(PROVIDER_UID)
    
    if not provider_mapping:
        print("❌ Failed to load coverage mapping.")
        # Fallback to hardcoded mapping based on your provider data
        provider_mapping = {
            "cargo": "CMT",
            "motor truck cargo": "CMT",
            "general liability": "CTGL",
            "commercial auto liability (w/o filings)": "AUTO BCAU",
            "commercial auto liability (with filings)": "AUTO BCAU",
            "commercial auto (assigned risk)": "AUTO BCAU",
            "non-trucking liability": "NTL",
            "physical damage": "AUTO PD"
        }
    
    print(f"\n📊 Provider Coverage Mapping Loaded:")
    print("-" * 60)
    for original, mapped in sorted(provider_mapping.items()):
        print(f"  {original:40} → {mapped}")
    print("-" * 60)
    
    # Get all policies for this provider
    print(f"\n🔍 Fetching policies for provider {PROVIDER_UID}...")
    rows = get_policies_from_db(PROVIDER_UID)
    
    if not rows:
        print("❌ No policies found for this provider")
        return
    
    print(f"✅ Found {len(rows)} policies")
    
    # Analyze coverage codes for debugging
    unique_coverage_codes = {}
    mapped_to_othr = []  # Changed from mapped_to_other
    
    for row in rows:
        code = row["coverage_code"]
        if code:
            if code not in unique_coverage_codes:
                unique_coverage_codes[code] = 0
            unique_coverage_codes[code] += 1
            
            # Check if this code will be mapped to "OTHR"
            mapped = map_coverage_code(code, provider_mapping)
            if mapped == "OTHR":  # Changed from "OTHER"
                if code not in mapped_to_othr:
                    mapped_to_othr.append(code)
    
    print(f"\n📊 Coverage Code Analysis:")
    print(f"Total unique coverage codes: {len(unique_coverage_codes)}")
    print(f"Codes that will use 'OTHR': {len(mapped_to_othr)}")  # Changed from 'OTHER'
    print("-" * 60)
    
    # Sort by frequency
    sorted_codes = sorted(unique_coverage_codes.items(), key=lambda x: x[1], reverse=True)
    
    print("Top coverage codes by frequency:")
    for code, count in sorted_codes[:15]:
        mapped_code = map_coverage_code(code, provider_mapping)
        status = "✓" if mapped_code != "OTHR" else "⚠️"  # Changed from "OTHER"
        print(f"  {status} {code:38} → {mapped_code:15} (count: {count})")
    
    if len(sorted_codes) > 15:
        print(f"  ... and {len(sorted_codes) - 15} more unique codes")
    
    # Show codes that will use "OTHR"
    if mapped_to_othr:  # Changed from mapped_to_other
        print(f"\n⚠️  Coverage codes that will use 'OTHR':")  # Changed from 'OTHER'
        for code in mapped_to_othr[:10]:
            print(f"  - {code}")
        if len(mapped_to_othr) > 10:
            print(f"  ... and {len(mapped_to_othr) - 10} more")
    
    print("-" * 60)
    
    # Group by account
    accounts = {}
    for row in rows:
        account = row["account_number"]
        if not account:
            continue
        
        # Clean account number
        account_clean = str(account).strip()
        if not account_clean:
            continue
        
        # Try to convert to int if possible
        try:
            account_int = int(account_clean)
            account_key = account_int
        except ValueError:
            account_key = account_clean
        
        if account_key not in accounts:
            accounts[account_key] = []
        
        # Use the database mapping
        coverage = map_coverage_code(row["coverage_code"], provider_mapping)
        premium = float(row["premium"]) if row["premium"] else 0.0
        
        accounts[account_key].append({
            "New_Policy_Number": row["policy_number"],
            "Matching_Premium": premium,
            "Matching_Coverage": coverage,
            "Original_Coverage": row["coverage_code"]
        })
    
    if not accounts:
        print("❌ No valid accounts found")
        return
    
    print(f"\n📦 Found {len(accounts)} accounts with {len(rows)} total policies")
    
    # Ask for confirmation ONCE at the beginning
    print(f"\n{'='*80}")
    print(f"READY TO PROCESS ALL ACCOUNTS")
    print(f"{'='*80}")
    print(f"Total accounts to process: {len(accounts)}")
    print(f"Total policies to update: {len(rows)}")
    
    confirm = input(f"\n📝 Process ALL {len(accounts)} accounts automatically? (y/n): ").strip().lower()
    if confirm != 'y':
        print(f"⏹️  Script cancelled by user")
        return
    
    print(f"\n🚀 Starting automatic processing of all accounts...")
    print(f"   (No further confirmations required)")
    
    # Process each account AUTOMATICALLY
    results = []
    account_count = 0
    
    for account_number, policies in accounts.items():
        account_count += 1
        print(f"\n{'='*60}")
        print(f"[{account_count}/{len(accounts)}] Account: {account_number}")
        print(f"Policies to update: {len(policies)}")
        print(f"{'='*60}")
        
        # Show summary of coverage mappings for this account
        coverage_summary = {}
        for policy in policies:
            coverage = policy['Matching_Coverage']
            if coverage not in coverage_summary:
                coverage_summary[coverage] = 0
            coverage_summary[coverage] += 1
        
        print("Coverage summary:")
        for coverage, count in coverage_summary.items():
            print(f"  {coverage}: {count} policies")
        
        # Call API AUTOMATICALLY (no confirmation)
        result = call_update_api(account_number, policies)
        
        # Save result
        results.append({
            "account_number": account_number,
            "policies_count": len(policies),
            "result": result
        })
        
        # Show immediate result
        if result.get("IsSuccessful", False):
            print(f"✅ SUCCESS: Account {account_number} updated")
            if result.get("Data"):
                print(f"Message: {result['Data']}")
        else:
            print(f"❌ FAILED: Account {account_number}")
            if result.get("Errors"):
                for error in result["Errors"]:
                    print(f"Error: {error}")
        
        # Brief pause between API calls (1 second)
        if account_count < len(accounts):
            time.sleep(1)
    
    # Generate report
    print(f"\n{'='*80}")
    print("📊 UPDATE COMPLETE - GENERATING REPORT")
    print(f"{'='*80}")
    
    successful = [r for r in results if r["result"].get("IsSuccessful", False)]
    failed = [r for r in results if not r["result"].get("IsSuccessful", False)]
    
    print(f"\nSummary:")
    print(f"Total accounts processed: {len(results)}")
    print(f"✅ Successful: {len(successful)}")
    print(f"❌ Failed: {len(failed)}")
    print(f"Total policies attempted: {sum(r['policies_count'] for r in results)}")
    
    # Calculate success rate
    if results:
        success_rate = (len(successful) / len(results)) * 100
        print(f"Success rate: {success_rate:.1f}%")
    
    # Show some statistics
    if successful:
        print(f"\n✅ Successful Accounts (first 5):")
        for result in successful[:5]:
            print(f"  Account {result['account_number']}: {result['policies_count']} policies")
        if len(successful) > 5:
            print(f"  ... and {len(successful) - 5} more")
    
    if failed:
        print(f"\n❌ Failed Accounts (first 5):")
        for result in failed[:5]:
            account_num = result['account_number']
            errors = result['result'].get('Errors', [])
            error_msg = errors[0] if errors else "Unknown error"
            print(f"  Account {account_num}: {error_msg}")
        if len(failed) > 5:
            print(f"  ... and {len(failed) - 5} more")
    
    # Save detailed results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = f"firstlink_update_report_{timestamp}.json"
    
    report_data = {
        "timestamp": timestamp,
        "provider_uid": PROVIDER_UID,
        "credentials_used": {
            "username": FIRSTLINK_USERNAME,
            "url": FIRSTLINK_URL
        },
        "coverage_mapping_used": provider_mapping,
        "coverage_analysis": {
            "total_unique_codes": len(unique_coverage_codes),
            "mapped_to_othr": mapped_to_othr,  # Changed from mapped_to_other
            "code_frequency": dict(sorted_codes[:20])
        },
        "summary": {
            "total_accounts": len(results),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": f"{success_rate:.1f}%" if results else "0%",
            "total_policies": sum(r["policies_count"] for r in results)
        },
        "detailed_results": results
    }
    
    with open(report_file, 'w') as f:
        json.dump(report_data, f, indent=2, default=str)
    
    print(f"\n📄 Detailed report saved to: {report_file}")
    
    # Also save a CSV summary if there are results
    if results:
        try:
            import csv
            
            csv_file = f"firstlink_update_summary_{timestamp}.csv"
            with open(csv_file, 'w', newline='') as csvfile:
                fieldnames = ['AccountNumber', 'PoliciesCount', 'Success', 'Errors']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                
                writer.writeheader()
                for result in results:
                    writer.writerow({
                        'AccountNumber': result['account_number'],
                        'PoliciesCount': result['policies_count'],
                        'Success': result['result'].get('IsSuccessful', False),
                        'Errors': '; '.join(result['result'].get('Errors', [])) if result['result'].get('Errors') else ''
                    })
            
            print(f"📊 CSV summary saved to: {csv_file}")
        except Exception as e:
            print(f"Note: Could not save CSV file: {e}")
    
    print(f"\n{'='*80}")
    print("🎉 SCRIPT COMPLETED")
    print(f"{'='*80}")

# ============================
# RUN SCRIPT
# ============================

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Script interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)