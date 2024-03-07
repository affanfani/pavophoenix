from fastapi import APIRouter

from app.utils.models import NewGeneralAgency, ResponseGeneralAgency

router = APIRouter()


@router.post("/", include_in_schema=False)
async def post_general_agency(
    general_agency: NewGeneralAgency,
) -> ResponseGeneralAgency:
    response = ResponseGeneralAgency.create_response(general_agency)
    return response


@router.get("/{uid}")
async def get_general_agency(uid: str) -> ResponseGeneralAgency:
    # TODO stub to get the general agency
    # DB code has not been written
    return uid
