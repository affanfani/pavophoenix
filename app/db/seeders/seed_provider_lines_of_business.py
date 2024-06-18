import json

from sqlalchemy import and_

from app.db.database import session_scope_context
from app.models.provider.provider_line_of_business import ProviderLineOfBusiness

with open('app/db/seeders/json/provider_lines_of_business.json', 'r') as file:
    seed_data = json.load(file)

def seed_provider_lines_of_business(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            record_exists = db_session.query(ProviderLineOfBusiness).filter(
                and_(
                    ProviderLineOfBusiness.line_of_business_uid == data["lob_uid"],
                    ProviderLineOfBusiness.provider_uid == data["provider_uid"]
                )
            ).first()
            
            if record_exists:
                print(f"Line of Business {data['lob_uid']} already exists for Provider: {data['provider_uid']}")
            else:
                new_record = ProviderLineOfBusiness(
                    provider_uid=data["provider_uid"],
                    line_of_business_uid=data["lob_uid"],
                    name=data["lob_alias"],
                )
                
                db_session.add(new_record)

                print(f"Line of Business added: {data['lob_uid']} for Provider: {data['provider_uid']}")