from fastapi import APIRouter

router = APIRouter()


@router.post("/", include_in_schema=False)
async def post_intermediary(intermediary: NewIntermediary) -> ResponseIntermediary:
    response = ResponseIntermediary.create_response(intermediary)
    return response


@router.get("/{uid}", include_in_schema=False)
async def get_intermediary(uid: str) -> ResponseIntermediary:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestIntermediary object
    interim = RequestIntermediary(uid=uid)
    response = ResponseIntermediary.create_response(interim)
    return response
