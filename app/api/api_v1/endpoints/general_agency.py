from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_general_agency(
    general_agency: models.NewGeneralAgency,
) -> models.ResponseGeneralAgency:
    response = models.ResponseGeneralAgency.create_response(general_agency)
    return response


@router.get("/{uid}")
async def get_general_agency(uid: str) -> models.ResponseGeneralAgency:
    # TODO stub to get the general agency
    # DB code has not been written
    return uid
