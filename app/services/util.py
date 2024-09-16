import os
import googlemaps
from geopy.geocoders import Nominatim

from app.db.database import session_scope
from sqlalchemy.orm import Session

from app.schemas.util import CarrierAddressRequestDTO

from app.utils.exceptions import ExistsException

class UtilService:
    
    def __init__(self, db: Session):
        # Initialize the service with database session
        self.db = db

    def get_carrier_address(self, request: CarrierAddressRequestDTO):
        
        map_client = googlemaps.Client(os.getenv("GOOGLE_API_KEY"))
        geolocator = Nominatim(user_agent="phoenixcarrieraddresses")

        full_query = f"{request.name}, {request.state}"

        response = map_client.places(query=full_query)
        results = response.get('results')

        print(f"Response: {results}")

        lat = results[0]['geometry']['location']['lat']
        lng = results[0]['geometry']['location']['lng']

        location = geolocator.reverse(f'{lat}, {lng}')

        address = location.raw['address']

        return {
            "address": results
        }