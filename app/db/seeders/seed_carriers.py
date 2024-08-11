import json

from app.db.database import session_scope_context
from app.models.carrier import Carrier

with open('app/db/seeders/json/carriers.json', 'r') as file:
    seed_data = json.load(file)

def seed_carriers(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            carrier_exists = db_session.query(Carrier).filter(Carrier.carrier_uid == data["carrier_uid"]).first()
            if carrier_exists:
                print(f"Carrier already exists: {data['carrier_name']}")
            else:
                new_lob = Carrier(
                    carrier_uid=data["carrier_uid"],
                    name=data["carrier_name"],
                )
                
                db_session.add(new_lob)

                print(f"Carrier added: {data['carrier_name']}")