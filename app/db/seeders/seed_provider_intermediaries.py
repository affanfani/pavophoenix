import json

from sqlalchemy import and_

from app.db.database import session_scope_context
from app.models.provider.provider_intermediary import ProviderIntermediary

with open('app/db/seeders/json/provider_intermediaries.json', 'r') as file:
    seed_data = json.load(file)

def seed_provider_intermediaries(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            provider_intermediary_exists = db_session.query(ProviderIntermediary).filter(
                and_(
                    ProviderIntermediary.intermediary_uid == data["intermediary_uid"],
                    ProviderIntermediary.provider_uid == data["provider_uid"]
                )
            ).first()
            
            if provider_intermediary_exists:
                print(f"Intermediary {data['intermediary_uid']} already exists for Provider: {data['provider_uid']}")
            else:
                intermediary_creds = json.loads(data['intermediary_creds'])
                search_code = intermediary_creds.get('SearchCode')
                
                new_record = ProviderIntermediary(
                    provider_uid=data["provider_uid"],
                    intermediary_uid=data["intermediary_uid"],
                    name=data["intermediary_name"],
                    reference=search_code
                )
                
                db_session.add(new_record)

                print(f"Intermediary added: {data['intermediary_uid']} for Provider: {data['provider_uid']}")