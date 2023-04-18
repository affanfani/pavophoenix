from fastapi import APIRouter
from app.api.api_v1.db.NewCarrier import save_carrier

from app.api.api_v1.models.NewCarrier import NewCarrier
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_carrier(
    carrier: NewCarrier,
) -> models.ResponseCarrier:
    # Use DB to save carrer
    # TODO add error handling
    # TODO dicuss the fact that this indirectly sets a uid
    save_carrier(carrier)

    # If we don't have a uid at this stage we have a problem
    if not carrier.uid:
        raise Exception("No uid was set for the carrier")

    response = models.ResponseCarrier.create_response(carrier)
    return response


@router.get("/{uid}")
async def get_carrier(uid: str) -> models.ResponseCarrier:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestCarrier object
    interim = models.RequestCarrier(uid=uid)
    response = models.ResponseCarrier.create_response(interim)
    return response
