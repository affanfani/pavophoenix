from fastapi import APIRouter
from ..models import policy as pol

router = APIRouter()


# @router.get("/{uid}")
# async def get_policy(uid: str) -> ResponsePolicy:
#     # because of the way I've put all the DB code into the class definitions
#     # the easiest way to pull all the application details is with a PatchPolicy object
#     interim = PatchPolicy(uid=uid)
#     response = ResponsePolicy.create_response(interim)
#     return response


@router.patch("/{uid}")
async def patch_policy(uid: str, policy: pol.PatchPolicyDTO) -> pol.PolicyResponseDTO:
    partial_policy = pol.Policy.from_dto(policy)
    await partial_policy.update_db()
    await partial_policy.update_from_db()
    policy_response = partial_policy.to_dto()
    return policy_response


# @router.delete("/{uid}")
# async def delete_policy(uid: str):
#     # TODO stub function for deleting a policy
#     # remember to mark the application as needing refreshed quotes
#     # remember to delete the policy from the "pleaseVerify" dictionary of the application, if applicable
#     return
