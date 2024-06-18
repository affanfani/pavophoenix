import json

from sqlalchemy import and_

from app.db.database import session_scope_context
from app.models.provider.provider_carrier import ProviderCarrier

with open('app/db/seeders/json/provider_carriers.json', 'r') as file:
    seed_data = json.load(file)

def seed_provider_carriers(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            provider_carrier_exists = db_session.query(ProviderCarrier).filter(
                and_(
                    ProviderCarrier.carrier_uid == data["carrier_uid"],
                    ProviderCarrier.provider_uid == data["provider_uid"]
                )
            ).first()
            
            if provider_carrier_exists:
                print(f"Carrier {data['carrier_uid']} already exists for Provider: {data['provider_uid']}")
            else:
                carrier_creds = json.loads(data['carrier_creds'])
                search_code = carrier_creds.get('SearchCode')
                
                new_record = ProviderCarrier(
                    provider_uid=data["provider_uid"],
                    carrier_uid=data["carrier_uid"],
                    name=data["carrier_name"],
                    reference=search_code
                )
                
                db_session.add(new_record)

                print(f"Carrier added: {data['carrier_uid']} for Provider: {data['provider_uid']}")