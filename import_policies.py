import pandas as pd
from pathlib import Path
from decimal import Decimal
from sqlalchemy import text
import re
import unicodedata

# Assuming you have these imports from your project structure
from app.db.database import session_scope_context as session_scope
from app.models.application.policy import Policy

FOLDER_PATH = "excel_files"  # folder containing all Excel files


def normalize_string(text):
    """Normalize strings for consistent comparison."""
    if pd.isna(text) or text is None:
        return ""
    
    # Convert to string
    text = str(text)
    
    # Normalize unicode characters
    text = unicodedata.normalize('NFKD', text)
    
    # Replace various apostrophe/quotation characters with simple '
    text = re.sub(r'[\u2018\u2019\u201A\u201B\u2032\u2035\u0060]', "'", text)
    
    # Remove extra whitespace and lower case
    text = text.strip().lower()
    
    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)
    
    return text


def read_excel_file(file_path):
    """Read and process a single Excel file."""
    print(f"Reading: {file_path.name}")
    
    try:
        # Try to read specific sheet if known
        try:
            df = pd.read_excel(file_path, sheet_name='Sheet4')
        except:
            df = pd.read_excel(file_path)
    except Exception as e:
        print(f"❌ Error reading {file_path.name}: {e}")
        return []
    
    # Store file source for debugging
    file_source = file_path.name
    
    # Normalize column names (strip whitespace, lower case)
    df.columns = df.columns.str.strip()
    
    # Debug: Show original columns
    print(f"  Original columns: {list(df.columns)}")
    
    # Map column names to our standard names
    column_mapping = {}
    
    for col in df.columns:
        col_lower = str(col).lower()
        
        if 'policy' in col_lower and ('number' in col_lower or 'no' in col_lower):
            column_mapping[col] = 'policy_number'
        elif 'insured' in col_lower:
            column_mapping[col] = 'insured'
        elif 'written premium' in col_lower or ('premium' in col_lower and 'written' in col_lower):
            column_mapping[col] = 'premium_amount'
        elif 'agency' in col_lower:
            column_mapping[col] = 'agency'
        elif 'account' in col_lower and 'number' in col_lower:
            column_mapping[col] = 'account_number'
    
    # Apply the mapping
    df = df.rename(columns=column_mapping)
    
    print(f"  Mapped columns: {list(df.columns)}")
    
    # Check required columns
    required_columns = ['policy_number', 'insured', 'premium_amount', 'agency']
    missing_columns = [col for col in required_columns if col not in df.columns]
    
    if missing_columns:
        print(f"❌ Missing required columns: {missing_columns}")
        return []
    
    # Clean and normalize data
    records = []
    
    for idx, row in df.iterrows():
        # Get values with fallbacks
        policy_number = str(row.get('policy_number', '')).strip()
        insured_name = str(row.get('insured', '')).strip()
        agency_name = str(row.get('agency', '')).strip()
        premium_amount = row.get('premium_amount')
        account_number = str(row.get('account_number', '')).strip() if 'account_number' in row else ''
        
        # Skip if policy number is empty or TBD
        if not policy_number or policy_number.upper() == 'TBD':
            continue
        
        # Check transaction type if exists
        if 'Transaction Type' in df.columns or 'transaction_type' in df.columns:
            trans_col = 'Transaction Type' if 'Transaction Type' in df.columns else 'transaction_type'
            trans_type = str(row.get(trans_col, '')).strip().lower()
            if trans_type != 'new':
                continue
        
        # Normalize names for matching
        insured_normalized = normalize_string(insured_name)
        agency_normalized = normalize_string(agency_name)
        account_normalized = normalize_string(account_number) if account_number else ''
        
        record = {
            'policy_number': policy_number,
            'insured': insured_name,
            'insured_normalized': insured_normalized,
            'agency': agency_name,
            'agency_normalized': agency_normalized,
            'premium_amount': premium_amount,
            'account_number': account_number,
            'account_normalized': account_normalized,
            'file_source': file_source,
            'row_index': idx + 2  # Excel is 1-indexed, header is row 1
        }
        
        records.append(record)
    
    print(f"  Processed {len(records)} valid records")
    return records


def read_all_excels(folder_path):
    """Read all Excel files from the specified folder."""
    folder = Path(folder_path)
    all_records = []
    
    # Create folder if it doesn't exist
    folder.mkdir(exist_ok=True)
    
    # Loop through all .xlsx files in the folder
    for file_path in folder.glob("*.xlsx"):
        records = read_excel_file(file_path)
        all_records.extend(records)
    
    return all_records


def run_import():
    """Main function to run the import process."""
    print("=" * 60)
    print("POLICY NUMBER IMPORT - DEBUG VERSION")
    print("=" * 60)
    
    # Read Excel files
    records = read_all_excels(FOLDER_PATH)
    print(f"\nTotal valid rows loaded from Excel files: {len(records)}")
    
    if not records:
        print("❌ No records found. Check Excel file column names.")
        return []
    
    # First, let's do a test run to see matching issues
    print("\n" + "=" * 60)
    print("TEST RUN - Checking database matches")
    print("=" * 60)
    
    with session_scope() as db:
        # Get policies from database
        sql = text("""
            SELECT 
                p.policy_uid,
                p.policy_number as db_policy_number,
                p.premium as db_premium,
                i.name AS insured_name,
                ag.name AS agency_name,
                JSON_UNQUOTE(
                    JSON_EXTRACT(REPLACE(q.external_identifiers, "'", '"'), '$.AccountNumber')
                ) AS account_number,
                a.id as application_id
            FROM policies p
            JOIN applications a ON a.id = p.application_id
            JOIN quotes q ON q.application_id = a.id
            JOIN insureds i ON i.insured_uid = a.insured_uid
            JOIN agencies ag ON ag.agency_uid = a.agency_uid
            WHERE q.status = 'accepted'
            ORDER BY i.name, ag.name
        """)
        
        result = db.execute(sql)
        db_policies = []
        
        for row in result:
            insured_normalized = normalize_string(row.insured_name) if row.insured_name else ""
            agency_normalized = normalize_string(row.agency_name) if row.agency_name else ""
            account_number = str(row.account_number).strip() if row.account_number else ""
            
            db_policies.append({
                'policy_uid': row.policy_uid,
                'db_policy_number': row.db_policy_number,
                'db_premium': row.db_premium,
                'insured_name': row.insured_name,
                'insured_normalized': insured_normalized,
                'agency_name': row.agency_name,
                'agency_normalized': agency_normalized,
                'account_number': account_number,
                'application_id': row.application_id
            })
        
        print(f"Found {len(db_policies)} policies in database")
        
        # Now try to match Excel records with database
        matches = []
        no_matches = []
        multiple_matches = []
        
        for excel_record in records:
            excel_insured = excel_record['insured_normalized']
            excel_agency = excel_record['agency_normalized']
            excel_account = excel_record['account_normalized']
            excel_policy = excel_record['policy_number']
            excel_premium = excel_record['premium_amount']
            
            # Find matching policies in database
            matching_db_policies = []
            
            for db_policy in db_policies:
                # Try to match by insured name (most important)
                insured_match = False
                agency_match = False
                account_match = False
                
                # Check insured name match (allow partial matches)
                if excel_insured and db_policy['insured_normalized']:
                    # Exact match
                    if excel_insured == db_policy['insured_normalized']:
                        insured_match = True
                    # Partial match (one contains the other)
                    elif (excel_insured in db_policy['insured_normalized'] or 
                          db_policy['insured_normalized'] in excel_insured):
                        insured_match = True
                
                # Check agency name match
                if excel_agency and db_policy['agency_normalized']:
                    if excel_agency == db_policy['agency_normalized']:
                        agency_match = True
                    elif (excel_agency in db_policy['agency_normalized'] or 
                          db_policy['agency_normalized'] in excel_agency):
                        agency_match = True
                # If Excel agency is empty but database has agency, still consider it
                elif not excel_agency and db_policy['agency_normalized']:
                    agency_match = True
                
                # Check account number match
                if excel_account and db_policy['account_number']:
                    db_account_normalized = normalize_string(db_policy['account_number'])
                    if excel_account == db_account_normalized:
                        account_match = True
                
                # If we have good matches, add to list
                if insured_match and (agency_match or account_match):
                    # Calculate match score
                    score = 0
                    if insured_match and excel_insured == db_policy['insured_normalized']:
                        score += 3
                    elif insured_match:
                        score += 2
                    
                    if agency_match and excel_agency == db_policy['agency_normalized']:
                        score += 2
                    elif agency_match:
                        score += 1
                    
                    if account_match:
                        score += 3
                    
                    # Check premium match
                    premium_match = False
                    if excel_premium is not None and db_policy['db_premium'] is not None:
                        try:
                            excel_premium_dec = Decimal(str(excel_premium)).quantize(Decimal('0.01'))
                            db_premium_dec = Decimal(str(db_policy['db_premium'])).quantize(Decimal('0.01'))
                            if excel_premium_dec == db_premium_dec:
                                premium_match = True
                                score += 2
                        except:
                            pass
                    
                    matching_db_policies.append({
                        **db_policy,
                        'match_score': score,
                        'premium_match': premium_match
                    })
            
            # Categorize the match result
            if len(matching_db_policies) == 0:
                no_matches.append({
                    **excel_record,
                    'reason': 'NO_MATCH_IN_DB',
                    'debug_info': {
                        'excel_insured': excel_record['insured'],
                        'excel_agency': excel_record['agency'],
                        'excel_account': excel_record['account_number']
                    }
                })
            elif len(matching_db_policies) == 1:
                matches.append({
                    **excel_record,
                    'db_policy': matching_db_policies[0],
                    'match_score': matching_db_policies[0]['match_score']
                })
            else:
                # Sort by match score
                matching_db_policies.sort(key=lambda x: x['match_score'], reverse=True)
                multiple_matches.append({
                    **excel_record,
                    'candidates': matching_db_policies,
                    'best_candidate': matching_db_policies[0],
                    'match_score': matching_db_policies[0]['match_score']
                })
        
        # Print summary
        print(f"\n📊 MATCHING SUMMARY:")
        print(f"   ✅ Exact/Single Matches: {len(matches)}")
        print(f"   ⚠️  Multiple Matches: {len(multiple_matches)}")
        print(f"   ❌ No Matches: {len(no_matches)}")
        
        # Show some examples of each category
        if matches:
            print(f"\n🔍 EXAMPLE MATCHES (first 5):")
            for match in matches[:5]:
                print(f"   Excel: '{match['insured']}' ({match['policy_number']})")
                print(f"     → DB: '{match['db_policy']['insured_name']}' ({match['db_policy']['db_policy_number']})")
                print(f"     Score: {match['match_score']}, Premium Match: {'Yes' if match['db_policy']['premium_match'] else 'No'}")
                print()
        
        if multiple_matches:
            print(f"\n🔍 EXAMPLE MULTIPLE MATCHES (first 3):")
            for match in multiple_matches[:3]:
                print(f"   Excel: '{match['insured']}' ({match['policy_number']})")
                print(f"     Found {len(match['candidates'])} candidates:")
                for i, cand in enumerate(match['candidates'][:3], 1):
                    print(f"     {i}. '{cand['insured_name']}' - Score: {cand['match_score']}, "
                          f"Policy: {cand['db_policy_number']}, "
                          f"Account: {cand['account_number']}")
                print()
        
        if no_matches:
            print(f"\n🔍 EXAMPLE NO MATCHES (first 5):")
            for nomatch in no_matches[:5]:
                print(f"   Excel: '{nomatch['insured']}'")
                print(f"     Agency: '{nomatch['agency'] or 'EMPTY'}'")
                print(f"     Account: '{nomatch['account_number'] or 'EMPTY'}'")
                print(f"     Policy: {nomatch['policy_number']}")
                print()
        
        # Now actually update the matched policies
        print("\n" + "=" * 60)
        print("UPDATING POLICIES")
        print("=" * 60)
        
        updated = 0
        failed = []
        
        # Process single matches
        for match in matches:
            excel_policy_number = match['policy_number']
            db_policy_uid = match['db_policy']['policy_uid']
            db_current_policy_number = match['db_policy']['db_policy_number']
            
            # Skip if already has this policy number
            if db_current_policy_number == excel_policy_number:
                print(f"⚠️  Policy {db_policy_uid} already has number: {excel_policy_number}")
                failed.append({
                    **match,
                    'reason': 'ALREADY_HAS_POLICY_NUMBER',
                    'db_policy_uid': db_policy_uid
                })
                continue
            
            # Check if policy number already exists on another policy
            existing_policy = db.query(Policy).filter(
                Policy.policy_number == excel_policy_number,
                Policy.policy_uid != db_policy_uid
            ).first()
            
            if existing_policy:
                print(f"❌ Policy number '{excel_policy_number}' already exists on policy UID={existing_policy.policy_uid}")
                failed.append({
                    **match,
                    'reason': 'POLICY_NUMBER_DUPLICATE',
                    'existing_policy_uid': existing_policy.policy_uid
                })
                continue
            
            # Update the policy
            policy = db.query(Policy).filter(Policy.policy_uid == db_policy_uid).first()
            if policy:
                old_number = policy.policy_number
                policy.policy_number = excel_policy_number
                db.add(policy)
                
                print(f"✅ UPDATED: {db_policy_uid}")
                print(f"   From: '{old_number}' → To: '{excel_policy_number}'")
                print(f"   Insured: {match['insured']}")
                print(f"   Agency: {match['agency'] or 'N/A'}")
                if match['account_number']:
                    print(f"   Account: {match['account_number']}")
                
                updated += 1
            else:
                print(f"❌ Policy UID {db_policy_uid} not found")
                failed.append({
                    **match,
                    'reason': 'POLICY_NOT_FOUND',
                    'db_policy_uid': db_policy_uid
                })
        
        # Process multiple matches (use the best candidate)
        for match in multiple_matches:
            best_candidate = match['best_candidate']
            excel_policy_number = match['policy_number']
            db_policy_uid = best_candidate['policy_uid']
            db_current_policy_number = best_candidate['db_policy_number']
            
            # Only update if match score is high enough
            if best_candidate['match_score'] >= 4:  # Adjust threshold as needed
                # Check if already has this policy number
                if db_current_policy_number == excel_policy_number:
                    print(f"⚠️  Policy {db_policy_uid} already has number: {excel_policy_number}")
                    failed.append({
                        **match,
                        'reason': 'ALREADY_HAS_POLICY_NUMBER',
                        'db_policy_uid': db_policy_uid
                    })
                    continue
                
                # Check for duplicates
                existing_policy = db.query(Policy).filter(
                    Policy.policy_number == excel_policy_number,
                    Policy.policy_uid != db_policy_uid
                ).first()
                
                if existing_policy:
                    print(f"❌ Policy number '{excel_policy_number}' already exists")
                    failed.append({
                        **match,
                        'reason': 'POLICY_NUMBER_DUPLICATE',
                        'existing_policy_uid': existing_policy.policy_uid
                    })
                    continue
                
                # Update the policy
                policy = db.query(Policy).filter(Policy.policy_uid == db_policy_uid).first()
                if policy:
                    old_number = policy.policy_number
                    policy.policy_number = excel_policy_number
                    db.add(policy)
                    
                    print(f"✅ UPDATED (from multiple): {db_policy_uid}")
                    print(f"   From: '{old_number}' → To: '{excel_policy_number}'")
                    print(f"   Insured: {match['insured']}")
                    print(f"   Match Score: {best_candidate['match_score']}")
                    print(f"   Chosen from {len(match['candidates'])} candidates")
                    
                    updated += 1
                else:
                    print(f"❌ Policy UID {db_policy_uid} not found")
                    failed.append({
                        **match,
                        'reason': 'POLICY_NOT_FOUND',
                        'db_policy_uid': db_policy_uid
                    })
            else:
                print(f"⚠️  Skipping low-score match for '{match['insured']}'")
                print(f"   Score: {best_candidate['match_score']}, Needed: 4")
                failed.append({
                    **match,
                    'reason': 'LOW_MATCH_SCORE',
                    'match_score': best_candidate['match_score'],
                    'candidates': match['candidates']
                })
        
        # Add no-matches to failed list
        for nomatch in no_matches:
            failed.append(nomatch)
        
        print("\nCommitting changes to database...")
        db.commit()
    
    # Generate reports
    generate_reports(updated, failed, matches, multiple_matches, no_matches)
    
    return failed


def generate_reports(updated, failed, matches, multiple_matches, no_matches):
    """Generate detailed reports."""
    folder = Path(FOLDER_PATH)
    
    print("\n" + "=" * 60)
    print("GENERATING REPORTS")
    print("=" * 60)
    
    # 1. Create summary report
    summary_data = {
        'total_excel_records': len(matches) + len(multiple_matches) + len(no_matches),
        'single_matches': len(matches),
        'multiple_matches': len(multiple_matches),
        'no_matches': len(no_matches),
        'successfully_updated': updated,
        'failed': len(failed),
        'success_rate': f"{(updated / (len(matches) + len(multiple_matches)) * 100):.1f}%" if (len(matches) + len(multiple_matches)) > 0 else "0%"
    }
    
    summary_df = pd.DataFrame([summary_data])
    summary_file = folder / "import_summary.csv"
    summary_df.to_csv(summary_file, index=False)
    print(f"📊 Summary report saved to: {summary_file}")
    
    # 2. Create detailed failed report
    if failed:
        failed_data = []
        for f in failed:
            failed_record = {
                'excel_policy_number': f.get('policy_number', ''),
                'excel_insured': f.get('insured', ''),
                'excel_agency': f.get('agency', ''),
                'excel_account': f.get('account_number', ''),
                'excel_premium': f.get('premium_amount', ''),
                'reason': f.get('reason', ''),
                'file_source': f.get('file_source', ''),
                'row_index': f.get('row_index', '')
            }
            
            # Add debug info for no matches
            if f.get('reason') == 'NO_MATCH_IN_DB' and 'debug_info' in f:
                debug = f['debug_info']
                failed_record.update({
                    'debug_insured': debug.get('excel_insured', ''),
                    'debug_agency': debug.get('excel_agency', ''),
                    'debug_account': debug.get('excel_account', '')
                })
            
            # Add candidate info for multiple matches
            if f.get('reason') == 'LOW_MATCH_SCORE':
                failed_record['match_score'] = f.get('match_score', '')
                failed_record['candidate_count'] = len(f.get('candidates', []))
            
            failed_data.append(failed_record)
        
        failed_df = pd.DataFrame(failed_data)
        failed_file = folder / "failed_records.csv"
        failed_df.to_csv(failed_file, index=False)
        print(f"📁 Failed records saved to: {failed_file}")
        
        # Group by reason
        reason_counts = failed_df['reason'].value_counts()
        print("\n📊 FAILURE REASONS:")
        for reason, count in reason_counts.items():
            print(f"  {reason}: {count}")
    
    # 3. Create success report
    if matches:
        success_data = []
        for match in matches:
            if 'db_policy' in match:
                success_record = {
                    'excel_policy_number': match['policy_number'],
                    'excel_insured': match['insured'],
                    'db_policy_number_old': match['db_policy']['db_policy_number'],
                    'db_policy_uid': match['db_policy']['policy_uid'],
                    'db_insured': match['db_policy']['insured_name'],
                    'db_agency': match['db_policy']['agency_name'],
                    'db_account': match['db_policy']['account_number'],
                    'match_score': match.get('match_score', ''),
                    'premium_match': match['db_policy'].get('premium_match', False)
                }
                success_data.append(success_record)
        
        success_df = pd.DataFrame(success_data)
        success_file = folder / "successful_updates.csv"
        success_df.to_csv(success_file, index=False)
        print(f"✅ Successful updates saved to: {success_file}")
    
    # 4. Create Excel file with account numbers for manual checking
    account_data = []
    for record in failed:
        if record.get('account_number'):
            account_data.append({
                'account_number': record['account_number'],
                'policy_number': record['policy_number'],
                'insured': record['insured'],
                'agency': record.get('agency', ''),
                'premium': record.get('premium_amount', ''),
                'reason': record.get('reason', ''),
                'file': record.get('file_source', ''),
                'row': record.get('row_index', '')
            })
    
    if account_data:
        account_df = pd.DataFrame(account_data)
        account_file = folder / "account_numbers_for_checking.xlsx"
        
        with pd.ExcelWriter(account_file, engine='openpyxl') as writer:
            # All records with account numbers
            account_df.to_excel(writer, sheet_name='All_Accounts', index=False)
            
            # Grouped by account number
            if not account_df.empty:
                grouped = account_df.groupby('account_number').agg({
                    'policy_number': 'count',
                    'insured': lambda x: ', '.join(sorted(set(x))),
                    'reason': lambda x: ', '.join(sorted(set(x)))
                }).reset_index()
                grouped.columns = ['Account Number', 'Policy Count', 'Insured Names', 'Failure Reasons']
                grouped.to_excel(writer, sheet_name='Grouped_by_Account', index=False)
            
            # Grouped by failure reason
            reason_summary = account_df['reason'].value_counts().reset_index()
            reason_summary.columns = ['Failure Reason', 'Count']
            reason_summary.to_excel(writer, sheet_name='Failure_Reasons', index=False)
        
        print(f"🔍 Account analysis saved to: {account_file}")


def find_specific_policy_in_db():
    """Helper function to manually check specific policies in database."""
    with session_scope() as db:
        # Example: Find a specific insured
        search_name = "4G'S SUPERIOR TRANSPORT LLC"
        sql = text("""
            SELECT 
                p.policy_uid,
                p.policy_number,
                p.premium,
                i.name AS insured_name,
                ag.name AS agency_name,
                JSON_UNQUOTE(
                    JSON_EXTRACT(REPLACE(q.external_identifiers, "'", '"'), '$.AccountNumber')
                ) AS account_number,
                a.id as application_id
            FROM policies p
            JOIN applications a ON a.id = p.application_id
            JOIN quotes q ON q.application_id = a.id
            JOIN insureds i ON i.insured_uid = a.insured_uid
            JOIN agencies ag ON ag.agency_uid = a.agency_uid
            WHERE q.status = 'accepted'
            AND i.name LIKE :search
            ORDER BY i.name
        """)
        
        result = db.execute(sql, {'search': f'%{search_name}%'})
        
        print(f"\n🔍 Searching for: {search_name}")
        for row in result:
            print(f"  Policy UID: {row.policy_uid}")
            print(f"  Policy #: {row.policy_number}")
            print(f"  Insured: {row.insured_name}")
            print(f"  Agency: {row.agency_name}")
            print(f"  Account: {row.account_number}")
            print(f"  Premium: {row.premium}")
            print()


if __name__ == '__main__':
    # Run the import
    failed = run_import()
    
    # Optional: Check specific policies
    # find_specific_policy_in_db()
    
    print("\n" + "=" * 60)
    print("IMPORT COMPLETE")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Check 'failed_records.csv' for detailed failure reasons")
    print("2. Check 'account_numbers_for_checking.xlsx' for account-based issues")
    print("3. Review 'successful_updates.csv' for what was updated")
    print("4. Run 'find_specific_policy_in_db()' to debug specific cases")