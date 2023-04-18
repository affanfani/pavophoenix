from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_carrier(
    carrier: models.NewCarrier,
) -> models.ResponseCarrier:
    response = models.ResponseCarrier.create_response(carrier)
    return response


@router.get("/{uid}")
async def get_carrier(uid: str) -> models.ResponseCarrier:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestCarrier object
    interim = models.RequestCarrier(uid=uid)
    response = models.ResponseCarrier.create_response(interim)
    return response
