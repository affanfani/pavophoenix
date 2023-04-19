from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.NewApplication import create_new_application

from app.api.api_v1.models.NewApplication import NewApplication
from ....utils import models

router = APIRouter()


@router.post("/")
async def post_application(
    application: NewApplication,
) -> models.ResponseApplication:
    new_application = create_new_application(application)
    print("transformed application: ", new_application)

    if not new_application.uid:
        raise HTTPException(
            status_code=500, detail="No uid was set for the application"
        )

    response = models.ResponseApplication.create_response(new_application)
    return response


@router.patch("/{uid}")
async def patch_application(uid: str, application: dict) -> models.ResponseApplication:
    # workaround, since I accidentally included UID in the class itself
    patch_application = models.PatchApplication(uid=uid, **application)
    response = models.ResponseApplication.create_response(patch_application)
    return response


@router.get("/{uid}")
async def get_application(uid: str) -> models.ResponseApplication:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchApplication object
    interim = models.PatchApplication(uid=uid)
    response = models.ResponseApplication.create_response(interim)
    return response
