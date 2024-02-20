from app.db.database import session_scope

from app.models.oauth.scope_level import ScopeLevel

seed_data = [
    {
        "id": "1",
        "name": "Pavo_internal",
        "allowedScopes": "*:api *:embed *:internal"
    },
    {
        "id": "2",
        "name": "Feathery",
        "allowedScopes": "*:api *:embed *:internal"
    },
    {
        "id": "3",
        "name": "Partner Embed",
        "allowedScopes": "*:agency *:application *:embed"
    },
    {
        "id": "4",
        "name": "Partner Native",
        "allowedScopes": "*:api"
    },
]

def seed_scopelevels(seed_data=seed_data):
    
    with session_scope() as db_session:

        for data in seed_data:
            # Check if record with the same name already exists
            scopelevel_exists = db_session.query(ScopeLevel).filter(ScopeLevel.name == data["name"]).first()
            if scopelevel_exists:
                print(f"ScopeLevel already exists: {data['name']}")
            else:
                new_scopelevel = ScopeLevel(
                    id=data["id"],
                    name=data["name"],
                    allowed_scopes=data["allowedScopes"]
                )
                
                db_session.add(new_scopelevel)

                print(f"ScopeLevel added: {data['name']}")