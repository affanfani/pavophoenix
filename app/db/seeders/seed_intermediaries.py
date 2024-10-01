import json

from app.db.database import session_scope_context
from app.models.intermediary import Intermediary

with open('app/db/seeders/json/intermediaries.json', 'r') as file:
    seed_data = json.load(file)

def seed_intermediaries(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            intermediary_exists = db_session.query(Intermediary).filter(Intermediary.intermediary_uid == data["intermediary_uid"]).first()
            if intermediary_exists:
                print(f"Intermediary already exists: {data['intermediary_name']}")
            else:
                new_lob = Intermediary(
                    intermediary_uid=data["intermediary_uid"],
                    name=data["intermediary_name"],
                )
                
                db_session.add(new_lob)

                print(f"Intermediary added: {data['intermediary_name']}")