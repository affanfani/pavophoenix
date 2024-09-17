import json

from app.db.database import session_scope_context
from app.models.carrier import Carrier
from app.models.address import Address
from app.models.intermediary import Intermediary
from app.models.provider.provider_carrier import ProviderCarrier

from app.models.provider.provider_intermediary import ProviderIntermediary
from app.schemas.address import AddressDTO
from app.services.address import AddressService

with open('app/db/seeders/json/carriers_with_address.json', 'r') as file:
    seed_data_carriers = json.load(file)

with open('app/db/seeders/json/carrier_states.json', 'r') as file:
    seed_data_carrier_states = json.load(file)

with open('app/db/seeders/json/intermediaries_with_address.json', 'r') as file:
    seed_data_intermediaries = json.load(file)

def update_addresses(seed_data_carriers=seed_data_carriers, seed_data_intermediaries=seed_data_intermediaries):
    
    process_carriers = False
    process_carrier_states = False
    process_intermediaries = True
    
    with session_scope_context() as db_session:

        # Process Carriers

        if process_carriers:
            for data in seed_data_carriers:
                # Check if we find a carrier for Capital with same SearchCode
                provider_carrier_exists = (
                    db_session.query(ProviderCarrier)
                    .filter(
                        ProviderCarrier.provider_uid == "prov_2NhNBJKyZoHXfagPg3wfQk1Iev3",
                        ProviderCarrier.reference == data["SearchCode"]
                    ).first()
                )

                if provider_carrier_exists:
                    # update carrier with address
                    carrier = db_session.query(Carrier).filter(Carrier.carrier_uid == provider_carrier_exists.carrier_uid).first()
                    create_new_address = False
                    if carrier.address_uid:
                        address = db_session.query(Address).filter(Address.address_uid == carrier.address_uid).first()
                        # check if address is the same
                        if (
                            address.address1 == data["Address1"] and 
                            address.city == data["City"] and 
                            address.state == data["State"] and 
                            address.zip == str(data["Zip"]) and 
                            address.country == data["Country"]
                        ):
                            print(f"Carrier address already exists: {carrier.name}")
                        else:
                            create_new_address = True
                    else:
                        create_new_address = True
                    
                    if create_new_address:
                        # Create address
                        print(f"Creating new address for carrier: {carrier.name}")
                        
                        address_data = {
                            "address1": data["Address1"],
                            "address2": data["Address2"],
                            "city": data["City"],
                            "state": data["State"],
                            "zip": str(data["Zip"]),
                            "country": data["Country"],
                        }

                        address_dto = AddressDTO(**address_data)
                        address_service = AddressService(db_session, address_dto)
                        new_address = address_service.create()
                        carrier.address_uid = new_address.address_uid
                        db_session.commit()
                        print(f"Carrier address added: {carrier.name}")

                else:
                    print(f"ProviderCarrier not found: {data['SearchCode']}")

        # Process Carrier States

        if process_carrier_states:
            for data in seed_data_carrier_states:
                carrier = (
                    db_session.query(Carrier)
                    .filter(Carrier.carrier_uid == data["carrier_uid"])
                    .first()
                )

                if carrier:
                    # update carrier with address
                    carrier.state = data["state"]
                    db_session.commit()
                    print(f"Carrier state updated: {carrier.name}")
        
        # Process Intermediares

        if process_intermediaries:
            for data in seed_data_intermediaries:
                # Check if we find a intermediary for Capital with same SearchCode
                provider_intermediary_exists = (
                    db_session.query(ProviderIntermediary)
                    .filter(
                        ProviderIntermediary.provider_uid == "prov_2NhNBJKyZoHXfagPg3wfQk1Iev3",
                        ProviderIntermediary.reference == data["SearchCode"]
                    ).first()
                )

                if provider_intermediary_exists:
                    # update intermediary with address
                    intermediary = db_session.query(Intermediary).filter(Intermediary.intermediary_uid == provider_intermediary_exists.intermediary_uid).first()
                    create_new_address = False
                    if intermediary.address_uid:
                        address = db_session.query(Address).filter(Address.address_uid == intermediary.address_uid).first()
                        # check if address is the same
                        if (
                            address.address1 == data["Address1"] and 
                            address.city == data["City"] and 
                            address.state == data["State"] and 
                            address.zip == str(data["Zip"]) 
                        ):
                            print(f"Intermediary address already exists: {intermediary.name}")
                        else:
                            create_new_address = True
                    else:
                        create_new_address = True
                    
                    if create_new_address:
                        # Create address
                        print(f"Creating new address for intermediary: {intermediary.name}")
                        
                        address_data = {
                            "address1": data["Address1"],
                            "address2": data["Address2"],
                            "city": data["City"],
                            "state": data["State"],
                            "zip": str(data["Zip"]),
                            "country": "US",
                        }

                        address_dto = AddressDTO(**address_data)
                        address_service = AddressService(db_session, address_dto)
                        new_address = address_service.create()
                        intermediary.address_uid = new_address.address_uid
                        db_session.commit()
                        print(f"Intermediary address added: {intermediary.name}")

                else:
                    print(f"ProviderIntermediary not found: {data['SearchCode']}")