from app.db.database import session_scope_context

from app.models.provider.provider import Provider

seed_data = [
    {
        "providerUid": "prov_2NhNBJHqi9JVYBQirwpTFc0iTNw",
        "name": "Stetson Insurance Funding",
        "shortName": "stetson",
        "reference": "{\"OwnerSearchCode\": \"G106435\"}",
    },
    {
        "providerUid": "prov_2NhNBJJPlcstqE1K0KCcd0Ysixf",
        "name": "Agile Premium Finance",
        "shortName": "agile",
        "reference": "{\"OwnerSearchCode\": \"PGA-0001\"}",
    },
    {
        "providerUid": "prov_2NhNBJKyZoHXfagPg3wfQk1Iev3",
        "name": "Capital Premium Financing",
        "shortName": "capital",
        "reference": "{\"OwnerSearchCode\": \"G4509\"}",
    },
    {
        "providerUid": "prov_2iSLb4MAyRpPBOHVDaOk1aBKSPa",
        "name": "Input 1",
        "shortName": "input1",
        "reference": "",
    },
]

def seed_providers(seed_data=seed_data):
    
    with session_scope_context() as db_session:

        for data in seed_data:
            # Check if provider with the same UID already exists
            record_exists = db_session.query(Provider).filter(Provider.provider_uid == data["providerUid"]).first()
            if record_exists:
                print(f"Record already exists: {data['providerUid']}")
            else:
                new_provider = Provider(
                    provider_uid=data["providerUid"],
                    name=data["name"],
                    short_name=data["shortName"],
                )
                
                db_session.add(new_provider)

                print(f"Provider added: {data['providerUid']}")