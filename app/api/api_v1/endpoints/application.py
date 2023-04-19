from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.NewApplication import create_new_application

from app.api.api_v1.models.NewApplication import NewApplication
from app.utils.models import PatchApplication, ResponseApplication

router = APIRouter()


@router.post("/")
async def post_application(application: NewApplication) -> ResponseApplication:
    new_application = create_new_application(application)
    print("transformed application: ", new_application.json(indent=4))

    if not new_application.uid:
        raise HTTPException(
            status_code=500, detail="No UID was set for the application"
        )

    response = ResponseApplication.create_response(new_application)
    return response


@router.patch("/{uid}")
async def patch_application(uid: str, application: dict) -> ResponseApplication:
    # workaround, since I accidentally included UID in the class itself
    patch_application = PatchApplication(uid=uid, **application)
    response = ResponseApplication.create_response(patch_application)
    return response


@router.get("/{uid}")
async def get_application(uid: str) -> ResponseApplication:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchApplication object
    interim = PatchApplication(uid=uid)
    response = ResponseApplication.create_response(interim)
    return response
