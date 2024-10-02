import json

from app.db.database import session_scope_context
from app.models.line_of_business import LineOfBusiness

with open('app/db/seeders/json/lines_of_business.json', 'r') as file:
    seed_data = json.load(file)

def seed_lines_of_business(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            lob_exists = db_session.query(LineOfBusiness).filter(LineOfBusiness.line_of_business_uid == data["lob_uid"]).first()
            if lob_exists:
                print(f"Line of Business already exists: {data['lob_name']}")
            else:
                new_lob = LineOfBusiness(
                    line_of_business_uid=data["lob_uid"],
                    name=data["lob_name"],
                )
                
                db_session.add(new_lob)

                print(f"Line of Business added: {data['lob_name']}")