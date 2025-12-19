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


def check_policy_numbers_in_database():
    """Check if policy numbers from Excel are already present in database."""
    print("=" * 60)
    print("POLICY NUMBER VALIDATION CHECK")
    print("=" * 60)
    print("\nThis tool checks if policy numbers from Excel are already")
    print("present in the database for their corresponding applications.")
    print("=" * 60)
    
    # Read Excel files
    records = read_all_excels(FOLDER_PATH)
    print(f"\nTotal valid rows loaded from Excel files: {len(records)}")
    
    if not records:
        print("❌ No records found. Check Excel file column names.")
        return
    
    with session_scope() as db:
        # Get all policies from database with their current policy numbers
        print("\n" + "=" * 60)
        print("FETCHING POLICIES FROM DATABASE")
        print("=" * 60)
        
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
        
        # Check each Excel record against database
        print("\n" + "=" * 60)
        print("CHECKING EXCEL POLICY NUMBERS AGAINST DATABASE")
        print("=" * 60)
        
        validation_results = {
            'already_correct': [],      # Policy number already matches
            'needs_update': [],         # Policy number differs
            'no_match': [],             # No matching application found
            'multiple_matches': []      # Multiple possible matches
        }
        
        for excel_record in records:
            excel_policy = excel_record['policy_number']
            excel_insured = excel_record['insured_normalized']
            excel_agency = excel_record['agency_normalized']
            excel_account = excel_record['account_normalized']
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
            
            # Categorize the validation result
            if len(matching_db_policies) == 0:
                validation_results['no_match'].append({
                    **excel_record,
                    'reason': 'NO_MATCHING_APPLICATION',
                    'debug_info': {
                        'excel_insured': excel_record['insured'],
                        'excel_agency': excel_record['agency'],
                        'excel_account': excel_record['account_number']
                    }
                })
            elif len(matching_db_policies) == 1:
                db_policy = matching_db_policies[0]
                db_policy_number = db_policy['db_policy_number']
                
                # Check if policy number already matches
                if db_policy_number == excel_policy:
                    validation_results['already_correct'].append({
                        **excel_record,
                        'db_policy': db_policy,
                        'match_score': db_policy['match_score'],
                        'premium_match': db_policy['premium_match']
                    })
                else:
                    validation_results['needs_update'].append({
                        **excel_record,
                        'db_policy': db_policy,
                        'current_db_policy_number': db_policy_number,
                        'match_score': db_policy['match_score'],
                        'premium_match': db_policy['premium_match']
                    })
            else:
                # Sort by match score
                matching_db_policies.sort(key=lambda x: x['match_score'], reverse=True)
                best_candidate = matching_db_policies[0]
                
                # Check if any of the candidates already have this policy number
                existing_match = None
                for candidate in matching_db_policies:
                    if candidate['db_policy_number'] == excel_policy:
                        existing_match = candidate
                        break
                
                if existing_match:
                    validation_results['already_correct'].append({
                        **excel_record,
                        'db_policy': existing_match,
                        'match_score': existing_match['match_score'],
                        'premium_match': existing_match['premium_match'],
                        'candidate_count': len(matching_db_policies)
                    })
                else:
                    validation_results['multiple_matches'].append({
                        **excel_record,
                        'candidates': matching_db_policies,
                        'best_candidate': best_candidate,
                        'match_score': best_candidate['match_score'],
                        'reason': 'MULTIPLE_POSSIBLE_MATCHES'
                    })
        
        # Print summary
        print(f"\n📊 VALIDATION SUMMARY:")
        print(f"   ✅ Already Correct: {len(validation_results['already_correct'])}")
        print(f"   🔄 Needs Update: {len(validation_results['needs_update'])}")
        print(f"   ⚠️  Multiple Matches: {len(validation_results['multiple_matches'])}")
        print(f"   ❌ No Match Found: {len(validation_results['no_match'])}")
        
        # Show detailed breakdown
        print(f"\n🔍 DETAILED ANALYSIS:")
        
        if validation_results['already_correct']:
            print(f"\n✅ ALREADY CORRECT ({len(validation_results['already_correct'])} records):")
            print("   These policy numbers are already correctly set in the database.")
            for i, record in enumerate(validation_results['already_correct'][:5], 1):
                print(f"   {i}. Excel: '{record['insured']}'")
                print(f"      Policy #: {record['policy_number']}")
                print(f"      DB Policy UID: {record['db_policy']['policy_uid']}")
                print(f"      Match Score: {record['match_score']}")
            
            if len(validation_results['already_correct']) > 5:
                print(f"   ... and {len(validation_results['already_correct']) - 5} more")
        
        if validation_results['needs_update']:
            print(f"\n🔄 NEEDS UPDATE ({len(validation_results['needs_update'])} records):")
            print("   These records have different policy numbers in Excel vs Database.")
            for i, record in enumerate(validation_results['needs_update'][:5], 1):
                print(f"   {i}. Excel: '{record['insured']}'")
                print(f"      Excel Policy #: {record['policy_number']}")
                print(f"      DB Policy #: {record['current_db_policy_number']}")
                print(f"      DB Policy UID: {record['db_policy']['policy_uid']}")
                print(f"      Match Score: {record['match_score']}")
            
            if len(validation_results['needs_update']) > 5:
                print(f"   ... and {len(validation_results['needs_update']) - 5} more")
        
        if validation_results['multiple_matches']:
            print(f"\n⚠️  MULTIPLE MATCHES ({len(validation_results['multiple_matches'])} records):")
            print("   These records match multiple applications in the database.")
            for i, record in enumerate(validation_results['multiple_matches'][:3], 1):
                print(f"   {i}. Excel: '{record['insured']}'")
                print(f"      Excel Policy #: {record['policy_number']}")
                print(f"      Found {len(record['candidates'])} possible matches")
                print(f"      Best match score: {record['match_score']}")
            
            if len(validation_results['multiple_matches']) > 3:
                print(f"   ... and {len(validation_results['multiple_matches']) - 3} more")
        
        if validation_results['no_match']:
            print(f"\n❌ NO MATCH FOUND ({len(validation_results['no_match'])} records):")
            print("   These Excel records don't match any applications in the database.")
            for i, record in enumerate(validation_results['no_match'][:5], 1):
                print(f"   {i}. Excel: '{record['insured']}'")
                print(f"      Agency: '{record['agency'] or 'EMPTY'}'")
                print(f"      Account: '{record['account_number'] or 'EMPTY'}'")
                print(f"      Policy #: {record['policy_number']}")
            
            if len(validation_results['no_match']) > 5:
                print(f"   ... and {len(validation_results['no_match']) - 5} more")
        
        # Ask if user wants to update the ones that need updating
        if validation_results['needs_update']:
            print("\n" + "=" * 60)
            print("UPDATE OPTIONS")
            print("=" * 60)
            
            print(f"\nFound {len(validation_results['needs_update'])} records that need updating.")
            update_choice = input("\nDo you want to update these policy numbers? (yes/no): ")
            
            if update_choice.lower() == 'yes':
                update_policy_numbers(db, validation_results['needs_update'])
        
        # Generate comprehensive reports
        generate_validation_reports(validation_results, db_policies)


def update_policy_numbers(db, records_to_update):
    """Update policy numbers in the database."""
    print("\n" + "=" * 60)
    print("UPDATING POLICY NUMBERS")
    print("=" * 60)
    
    updated = 0
    failed_updates = []
    
    for record in records_to_update:
        excel_policy_number = record['policy_number']
        db_policy_uid = record['db_policy']['policy_uid']
        current_db_policy = record['current_db_policy_number']
        
        # Check if this policy number already exists on another policy
        existing_policy = db.query(Policy).filter(
            Policy.policy_number == excel_policy_number,
            Policy.policy_uid != db_policy_uid
        ).first()
        
        if existing_policy:
            print(f"❌ Policy number '{excel_policy_number}' already exists on policy UID={existing_policy.policy_uid}")
            failed_updates.append({
                **record,
                'update_reason': 'POLICY_NUMBER_DUPLICATE',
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
            print(f"   Insured: {record['insured']}")
            print(f"   Agency: {record['agency'] or 'N/A'}")
            if record['account_number']:
                print(f"   Account: {record['account_number']}")
            
            updated += 1
        else:
            print(f"❌ Policy UID {db_policy_uid} not found")
            failed_updates.append({
                **record,
                'update_reason': 'POLICY_NOT_FOUND',
                'db_policy_uid': db_policy_uid
            })
    
    print("\nCommitting changes to database...")
    db.commit()
    
    print(f"\n📊 UPDATE SUMMARY:")
    print(f"   ✅ Successfully updated: {updated}")
    print(f"   ❌ Failed updates: {len(failed_updates)}")
    
    return updated, failed_updates


def generate_validation_reports(validation_results, db_policies):
    """Generate comprehensive validation reports."""
    folder = Path(FOLDER_PATH)
    
    print("\n" + "=" * 60)
    print("GENERATING VALIDATION REPORTS")
    print("=" * 60)
    
    # 1. Create overall summary report
    total_excel = sum(len(v) for v in validation_results.values())
    
    summary_data = {
        'total_excel_records': total_excel,
        'total_db_policies': len(db_policies),
        'already_correct': len(validation_results['already_correct']),
        'needs_update': len(validation_results['needs_update']),
        'multiple_matches': len(validation_results['multiple_matches']),
        'no_match': len(validation_results['no_match']),
        'validation_coverage': f"{(len(validation_results['already_correct']) + len(validation_results['needs_update'])) / total_excel * 100:.1f}%" if total_excel > 0 else "0%"
    }
    
    summary_df = pd.DataFrame([summary_data])
    summary_file = folder / "policy_validation_summary.csv"
    summary_df.to_csv(summary_file, index=False)
    print(f"📊 Summary report saved to: {summary_file}")
    
    # 2. Create detailed report for each category
    if validation_results['already_correct']:
        already_correct_data = []
        for record in validation_results['already_correct']:
            already_correct_data.append({
                'excel_policy_number': record['policy_number'],
                'excel_insured': record['insured'],
                'excel_agency': record['agency'],
                'excel_account': record['account_number'],
                'excel_premium': record['premium_amount'],
                'db_policy_uid': record['db_policy']['policy_uid'],
                'db_policy_number': record['db_policy']['db_policy_number'],
                'db_insured': record['db_policy']['insured_name'],
                'db_agency': record['db_policy']['agency_name'],
                'db_account': record['db_policy']['account_number'],
                'match_score': record['match_score'],
                'premium_match': record['premium_match'],
                'file_source': record['file_source'],
                'row_index': record['row_index']
            })
        
        already_correct_df = pd.DataFrame(already_correct_data)
        already_correct_file = folder / "already_correct_policies.csv"
        already_correct_df.to_csv(already_correct_file, index=False)
        print(f"✅ Already correct policies saved to: {already_correct_file}")
    
    if validation_results['needs_update']:
        needs_update_data = []
        for record in validation_results['needs_update']:
            needs_update_data.append({
                'excel_policy_number': record['policy_number'],
                'excel_insured': record['insured'],
                'excel_agency': record['agency'],
                'excel_account': record['account_number'],
                'excel_premium': record['premium_amount'],
                'current_db_policy_number': record['current_db_policy_number'],
                'db_policy_uid': record['db_policy']['policy_uid'],
                'db_insured': record['db_policy']['insured_name'],
                'db_agency': record['db_policy']['agency_name'],
                'db_account': record['db_policy']['account_number'],
                'match_score': record['match_score'],
                'premium_match': record['premium_match'],
                'file_source': record['file_source'],
                'row_index': record['row_index'],
                'action_needed': 'UPDATE_POLICY_NUMBER'
            })
        
        needs_update_df = pd.DataFrame(needs_update_data)
        needs_update_file = folder / "needs_update_policies.csv"
        needs_update_df.to_csv(needs_update_file, index=False)
        print(f"🔄 Policies needing update saved to: {needs_update_file}")
    
    if validation_results['multiple_matches']:
        multiple_matches_data = []
        for record in validation_results['multiple_matches']:
            # Include top 3 candidates
            candidates_info = []
            for i, cand in enumerate(record['candidates'][:3], 1):
                candidates_info.append(f"Candidate {i}: UID={cand['policy_uid']}, Policy={cand['db_policy_number']}, Score={cand['match_score']}")
            
            multiple_matches_data.append({
                'excel_policy_number': record['policy_number'],
                'excel_insured': record['insured'],
                'excel_agency': record['agency'],
                'excel_account': record['account_number'],
                'excel_premium': record['premium_amount'],
                'candidate_count': len(record['candidates']),
                'best_match_score': record['match_score'],
                'best_candidate_uid': record['best_candidate']['policy_uid'],
                'best_candidate_policy': record['best_candidate']['db_policy_number'],
                'candidates_info': ' | '.join(candidates_info),
                'action_needed': 'MANUAL_REVIEW',
                'file_source': record['file_source'],
                'row_index': record['row_index']
            })
        
        multiple_matches_df = pd.DataFrame(multiple_matches_data)
        multiple_matches_file = folder / "multiple_matches_policies.csv"
        multiple_matches_df.to_csv(multiple_matches_file, index=False)
        print(f"⚠️  Multiple matches saved to: {multiple_matches_file}")
    
    if validation_results['no_match']:
        no_match_data = []
        for record in validation_results['no_match']:
            no_match_data.append({
                'excel_policy_number': record['policy_number'],
                'excel_insured': record['insured'],
                'excel_agency': record['agency'],
                'excel_account': record['account_number'],
                'excel_premium': record['premium_amount'],
                'reason': 'NO_MATCHING_APPLICATION',
                'debug_insured': record['debug_info']['excel_insured'],
                'debug_agency': record['debug_info']['excel_agency'],
                'debug_account': record['debug_info']['excel_account'],
                'action_needed': 'INVESTIGATE_MISSING_APPLICATION',
                'file_source': record['file_source'],
                'row_index': record['row_index']
            })
        
        no_match_df = pd.DataFrame(no_match_data)
        no_match_file = folder / "no_match_policies.csv"
        no_match_df.to_csv(no_match_file, index=False)
        print(f"❌ No match policies saved to: {no_match_file}")
    
    # 3. Create Excel file with all results for easy analysis
    all_data = []
    for category in validation_results:
        for record in validation_results[category]:
            record_data = {
                'excel_policy_number': record['policy_number'],
                'excel_insured': record['insured'],
                'excel_agency': record['agency'],
                'excel_account': record['account_number'],
                'excel_premium': record['premium_amount'],
                'validation_status': category.upper(),
                'match_score': record.get('match_score', 'N/A'),
                'premium_match': record.get('premium_match', 'N/A'),
                'file_source': record['file_source'],
                'row_index': record['row_index']
            }
            
            # Add database info if available
            if category in ['already_correct', 'needs_update']:
                record_data.update({
                    'db_policy_uid': record['db_policy']['policy_uid'],
                    'db_policy_number': record['db_policy']['db_policy_number'],
                    'db_insured': record['db_policy']['insured_name'],
                    'db_agency': record['db_policy']['agency_name']
                })
            
            if category == 'needs_update':
                record_data['current_db_policy_number'] = record['current_db_policy_number']
            
            all_data.append(record_data)
    
    if all_data:
        all_df = pd.DataFrame(all_data)
        all_file = folder / "policy_validation_complete.xlsx"
        
        with pd.ExcelWriter(all_file, engine='openpyxl') as writer:
            # Complete dataset
            all_df.to_excel(writer, sheet_name='All_Records', index=False)
            
            # Summary by status
            status_summary = all_df['validation_status'].value_counts().reset_index()
            status_summary.columns = ['Status', 'Count']
            status_summary.to_excel(writer, sheet_name='Status_Summary', index=False)
            
            # Summary by file source
            if 'file_source' in all_df.columns:
                file_summary = all_df['file_source'].value_counts().reset_index()
                file_summary.columns = ['File', 'Count']
                file_summary.to_excel(writer, sheet_name='File_Summary', index=False)
            
            # Account number analysis
            account_data = all_df[all_df['excel_account'].notna() & (all_df['excel_account'] != '')]
            if not account_data.empty:
                account_summary = account_data.groupby('excel_account').agg({
                    'excel_policy_number': 'count',
                    'excel_insured': lambda x: ', '.join(sorted(set(x))),
                    'validation_status': lambda x: ', '.join(sorted(set(x)))
                }).reset_index()
                account_summary.columns = ['Account Number', 'Policy Count', 'Insured Names', 'Statuses']
                account_summary.to_excel(writer, sheet_name='Account_Summary', index=False)
        
        print(f"📋 Complete validation report saved to: {all_file}")
    
    print(f"\n📁 All reports saved to: {folder}/")
    print("\n🔍 Next steps:")
    print("   1. Review 'needs_update_policies.csv' - These need policy number updates")
    print("   2. Review 'multiple_matches_policies.csv' - Needs manual review")
    print("   3. Review 'no_match_policies.csv' - Check why applications are missing")
    print("   4. Check 'policy_validation_complete.xlsx' for complete analysis")


def check_database_status():
    """Check current status of policy numbers in database."""
    with session_scope() as db:
        print("\n" + "=" * 60)
        print("CURRENT DATABASE STATUS")
        print("=" * 60)
        
        # Count policies by policy number status
        status_sql = text("""
            SELECT 
                CASE 
                    WHEN policy_number IS NULL THEN 'NULL'
                    WHEN policy_number = 'TBD' THEN 'TBD'
                    WHEN policy_number = '' THEN 'EMPTY'
                    ELSE 'ASSIGNED'
                END as status,
                COUNT(*) as count
            FROM policies p
            JOIN applications a ON a.id = p.application_id
            JOIN quotes q ON q.application_id = a.id
            WHERE q.status = 'accepted'
            GROUP BY 
                CASE 
                    WHEN policy_number IS NULL THEN 'NULL'
                    WHEN policy_number = 'TBD' THEN 'TBD'
                    WHEN policy_number = '' THEN 'EMPTY'
                    ELSE 'ASSIGNED'
                END
            ORDER BY status
        """)
        
        result = db.execute(status_sql)
        
        print("📊 Current Policy Number Status:")
        total = 0
        for row in result:
            print(f"   {row.status}: {row.count}")
            total += row.count
        
        print(f"   TOTAL: {total}")
        
        # Show sample of assigned policy numbers
        sample_sql = text("""
            SELECT p.policy_number, i.name as insured_name, ag.name as agency_name
            FROM policies p
            JOIN applications a ON a.id = p.application_id
            JOIN quotes q ON q.application_id = a.id
            JOIN insureds i ON i.insured_uid = a.insured_uid
            JOIN agencies ag ON ag.agency_uid = a.agency_uid
            WHERE q.status = 'accepted'
            AND p.policy_number IS NOT NULL
            AND p.policy_number != 'TBD'
            AND p.policy_number != ''
            ORDER BY p.policy_number
            LIMIT 10
        """)
        
        result = db.execute(sample_sql)
        
        print(f"\n🔍 Sample of assigned policy numbers (first 10):")
        for row in result:
            print(f"   {row.policy_number}: {row.insured_name} ({row.agency_name})")


if __name__ == '__main__':
    print("=" * 80)
    print("POLICY NUMBER VALIDATION TOOL")
    print("=" * 80)
    print("\nThis tool checks if policy numbers from Excel are already")
    print("present in the database for their corresponding applications.")
    print("\nIt will:")
    print("   1. Read policy numbers from Excel files")
    print("   2. Match them with applications in the database")
    print("   3. Identify which ones are already correct")
    print("   4. Identify which ones need updates")
    print("   5. Generate comprehensive reports")
    print("=" * 80)
    
    # First check current database status
    check_database_status()
    
    # Then run the validation
    check_policy_numbers_in_database()
    
    print("\n" + "=" * 60)
    print("VALIDATION COMPLETE")
    print("=" * 60)