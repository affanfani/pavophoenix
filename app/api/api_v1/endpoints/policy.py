from fastapi import APIRouter
from ....utils import models

router = APIRouter()


@router.get("/{uid}")
async def get_policy(uid: str) -> models.ResponsePolicy:
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchPolicy object
    interim = models.PatchPolicy(uid=uid)
    response = models.ResponsePolicy.create_response(interim)
    return response


@router.patch("/{uid}")
async def patch_policy(uid: str, policy: dict) -> models.ResponsePolicy:
    # workaround, since I accidentally included UID in the class itself
    patch_policy = models.PatchPolicy(uid=uid, **policy)
    response = models.ResponsePolicy.create_response(patch_policy)
    # remember to mark the application as needing refreshed quotes
    return response


@router.delete("/{uid}")
async def delete_policy(uid: str):
    # TODO stub function for deleting a policy
    # remember to mark the application as needing refreshed quotes
    # remember to delete the policy from the "pleaseVerify" dictionary of the application, if applicable
    return
