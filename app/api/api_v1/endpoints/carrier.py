from fastapi import APIRouter
from app.api.api_v1.db.carrier import find_carrier_by_uid, save_carrier

from app.api.api_v1.models.carrier import (
    NewCarrierDTO,
    ResponseCarrierDTO,
    map_carrier_to_response_carrier_dto,
    map_new_carrier_dto_to_carrier,
)

router = APIRouter()


@router.post("/")
async def post_carrier(carrierDto: NewCarrierDTO) -> ResponseCarrierDTO:
    # Use DB to save carrer
    # TODO add error handling
    # TODO dicuss the fact that this indirectly sets a uid
    carrier = map_new_carrier_dto_to_carrier(carrierDto)
    save_carrier(carrier)
    responseCarrier = map_carrier_to_response_carrier_dto(carrier)

    # If we don't have a uid at this stage we have a problem
    if not responseCarrier.uid:
        raise Exception("No UID was set for the carrier")

    return responseCarrier


@router.get("/{uid}")
async def get_carrier(uid: str) -> ResponseCarrierDTO:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestCarrier object
    interimDto = find_carrier_by_uid(uid)
    response = map_carrier_to_response_carrier_dto(interimDto)
    return response
