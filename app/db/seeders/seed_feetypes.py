from app.db.database import session_scope_context

from app.models.application.fee_type import FeeType

seed_data = [
    {
        "id": "1",
        "name": "Policy Fee",
    },
    {
        "id": "2",
        "name": "Broker Fee",
    },
    {
        "id": "3",
        "name": "Tax or Stamp Fee",
    },
]

def seed_feetypes(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            fee_type_exists = db_session.query(FeeType).filter(FeeType.name == data["name"]).first()
            if fee_type_exists:
                print(f"FeeType already exists: {data['name']}")
            else:
                new_fee_type = FeeType(
                    id=data["id"],
                    name=data["name"]
                )
                
                db_session.add(new_fee_type)

                print(f"FeeType added: {data['name']}")