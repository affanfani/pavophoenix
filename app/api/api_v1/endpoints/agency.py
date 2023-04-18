from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_agency(agency: models.NewAgency) -> models.ResponseAgency:
    response = models.ResponseAgency.create_response(agency)
    return response


@router.get("/{uid}")
async def get_agency(uid: str) -> models.ResponseAgency:
    # TODO stub to get the agency
    # DB code has not been written
    return uid
