from fastapi import APIRouter

from app.utils.models import RequestCarrier, ResponseCarrier
from app.api.api_v1.models.carrier import NewCarrierDTO
from app.api.api_v1.db.carrier import save_carrier

router = APIRouter()


# Only for us now low priority
@router.post("/", include_in_schema=False)
async def post_carrier(carrier: NewCarrierDTO) -> ResponseCarrier:
    # Use DB to save carrer
    # TODO add error handling
    # TODO dicuss the fact that this indirectly sets a uid
    save_carrier(carrier)

    # If we don't have a uid at this stage we have a problem
    if not carrier.uid:
        raise Exception("No UID was set for the carrier")

    response = ResponseCarrier.create_response(carrier)
    return response


@router.get("/{uid}")
async def get_carrier(uid: str) -> ResponseCarrier:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestCarrier object
    interim = RequestCarrier(uid=uid)
    response = ResponseCarrier.create_response(interim)
    return response
