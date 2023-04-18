from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.get("/{uid}")
async def get_insured(uid: str) -> models.ResponseInsured:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a RequestInsured object
    interim = models.RequestInsured(uid=uid)
    response = models.ResponseInsured.create_response(interim)
    return response


@router.patch("/{uid}")
async def patch_insured(uid: str, insured: dict) -> models.ResponseInsured:
    # workaround, since I accidentally included UID in the class itself
    patch_insured = models.PatchInsured(uid=uid, **insured)
    response = models.ResponseInsured.create_response(patch_insured)
    # remember to mark the application as needing refreshed quotes
    return response
