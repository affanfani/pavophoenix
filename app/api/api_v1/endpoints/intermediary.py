from fastapi import APIRouter
from app.utils.models import NewIntermediary, RequestIntermediary, ResponseIntermediary

router = APIRouter()


@router.post("/")
async def post_intermediary(intermediary: NewIntermediary) -> ResponseIntermediary:
    response = ResponseIntermediary.create_response(intermediary)
    return response


@router.get("/{uid}")
async def get_intermediary(uid: str) -> ResponseIntermediary:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestIntermediary object
    interim = RequestIntermediary(uid=uid)
    response = ResponseIntermediary.create_response(interim)
    return response
