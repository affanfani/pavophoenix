from fastapi import APIRouter
from app.utils.models import PatchPolicy, ResponsePolicy

router = APIRouter()

#


@router.get("/{uid}")
async def get_policy(uid: str) -> ResponsePolicy:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchPolicy object
    interim = PatchPolicy(uid=uid)
    response = ResponsePolicy.create_response(interim)
    return response


@router.patch("/{uid}")
async def patch_policy(uid: str, policy: dict) -> ResponsePolicy:
    # workaround, since I accidentally included UID in the class itself
    patch_policy = PatchPolicy(uid=uid, **policy)
    response = ResponsePolicy.create_response(patch_policy)
    # remember to mark the application as needing refreshed quotes
    return response


@router.delete("/{uid}")
async def delete_policy(uid: str):
    # TODO stub function for deleting a policy
    # remember to mark the application as needing refreshed quotes
    # remember to delete the policy from the "pleaseVerify" dictionary of the application, if applicable
    return
