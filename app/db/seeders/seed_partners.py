from app.db.database import session_scope_context

from app.models.partner import Partner

seed_data = [
    {
        "partnerUid": "part_2cbXhlKYZgOajZXHk9pP45kgokg",
        "name": "Pavo Insure",
        "shortName": "Pavo",
        "clientSecret": "$2b$12$7kQBgTBXqfuZZLGU2KnD7urjPhLls.xZdNaS9OU8kzMr7mbmjK6Cy",
        "scopeLevel": 1
    }
]

def seed_partners(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if partner with the same UID already exists
            partner_exists = db_session.query(Partner).filter(Partner.partner_uid == data["partnerUid"]).first()
            if partner_exists:
                print(f"Partner already exists: {data['partnerUid']}")
            else:
                new_partner = Partner(
                    partner_uid=data["partnerUid"],
                    name=data["name"],
                    short_name=data["shortName"],
                    client_secret=data["clientSecret"],
                    scope_level_id=data["scopeLevel"]
                )
                
                db_session.add(new_partner)

                print(f"Partner added: {data['partnerUid']}")