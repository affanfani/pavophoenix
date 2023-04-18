from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_intermediary(
    intermediary: models.NewIntermediary,
) -> models.ResponseIntermediary:
    response = models.ResponseIntermediary.create_response(intermediary)
    return response


@router.get("/{uid}")
async def get_intermediary(uid: str) -> models.ResponseIntermediary:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestIntermediary object
    interim = models.RequestIntermediary(uid=uid)
    response = models.ResponseIntermediary.create_response(interim)
    return response
