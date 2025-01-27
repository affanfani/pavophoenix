import json
import pandas as pd

from app.db.database import session_scope_context
from app.models.line_of_business import LineOfBusiness
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness

from app.utils.strings import generate_uid

# Load the CSV file
file_path = 'app/db/seeders/csv/new_lines_of_business.csv'
seed_data = pd.read_csv(file_path)

# Provider UIDs mapping
provider_uids = {
    'SUIPREM LOB': 'prov_2lFKIaaCUmEyQWfFHQmSQYi21xx',
    'INPUT1 LOB': 'prov_2iSLb4MAyRpPBOHVDaOk1aBKSPa',
    'STETSON LOB': 'prov_2NhNBJHqi9JVYBQirwpTFc0iTNw',
    'AGILE LOB': 'prov_2NhNBJJPlcstqE1K0KCcd0Ysixf',
    'CAPITAL LOB': 'prov_2NhNBJKyZoHXfagPg3wfQk1Iev3',
    'FIRST LOB': 'prov_2oCrYhrD7UEqKb5DfYWFwXpchqJ'
}

def seed_new_lines_of_business(seed_data=seed_data):
    
    with session_scope_context() as db_session:
        
        for _, row in seed_data.iterrows():
            # Handle lines_of_business table
            line_of_business_uid = row['line_of_business_uid']
            if pd.isna(line_of_business_uid):
                line_of_business_uid = generate_uid("lob")

            # Insert into lines_of_business
            new_lob = LineOfBusiness(
                line_of_business_uid=line_of_business_uid,
                name=row['PAVO NAME'],
            )
            db_session.add(new_lob)
            print(f"Line of Business added: {row['PAVO NAME']}")

            # Handle provider_lines_of_business table
            for provider_column, provider_uid in provider_uids.items():
                if pd.notna(row[provider_column]):
                    new_record = ProviderLineOfBusiness(
                        provider_uid=provider_uid,
                        line_of_business_uid=line_of_business_uid,
                        name=row[provider_column],
                    )
                    
                    db_session.add(new_record)

                    print(f"Line of Business added: {row['PAVO NAME']} for Provider: {provider_uid}")
                    