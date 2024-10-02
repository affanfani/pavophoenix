from app.db.database import session_scope_context

from app.models.contact_type import ContactType

seed_data = [
    {
        "id": "1",
        "name": "Agent",
    },
    {
        "id": "2",
        "name": "Insured",
    },
    {
        "id": "3",
        "name": "Carrier",
    },
    {
        "id": "4",
        "name": "Provider",
    },
]

def seed_contacttypes(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            contact_type_exists = db_session.query(ContactType).filter(ContactType.name == data["name"]).first()
            if contact_type_exists:
                print(f"ContactType already exists: {data['name']}")
            else:
                new_contact_type = ContactType(
                    id=data["id"],
                    name=data["name"]
                )
                
                db_session.add(new_contact_type)

                print(f"ContactType added: {data['name']}")