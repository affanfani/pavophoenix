from fastapi import APIRouter, Depends, HTTPException

from ..models import policy as pol
from ..middleware.jwt import assert_access_conditions

router = APIRouter()

# @router.get("/{uid}")
# async def get_policy(uid: str) -> ResponsePolicy:
#     # because of the way I've put all the DB code into the class definitions
#     # the easiest way to pull all the application details is with a PatchPolicy object
#     interim = PatchPolicy(uid=uid)
#     response = ResponsePolicy.create_response(interim)
#     return response


@router.patch("/")
async def patch_policy_no_path_parameters(
    policy: pol.PatchPolicyDTO,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["patch:policy"],
            required_claims=["applicationUID"],
        )
    ),
) -> pol.PolicyResponseDTO:
    """
    Workaround for Dais not yet supporting path parameters.
    """
    if not policy.uid:
        raise ValueError("must include policy UID")
    authorized_uids = pol.get_policy_uids_from_application_uid(jwt.applicationUID)
    if policy.uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to policyUID {policy.uid} from JSON request body",
        )

    if policy.is_only_policy_number:
        # TODO SOON we need a manual workaround for this case
        # or automated in another way from re-submitting the quote
        # because by this point the insured has *already purchased*!
        # BUT no matter what we do update our database with the policy number:
        await pol.update_policy_number(policy.uid, policy.policy_number)
        partial_policy = await pol.Policy.from_dto(policy)
    else:
        partial_policy = await pol.Policy.from_dto(policy)
        await partial_policy.update_policy_quote_defaults()
        await partial_policy.update_db()
    await partial_policy.update_from_db()
    response = partial_policy.to_dto()
    return response


# TODO consider using /bind endpoint instead for adding policy number (policy.is_only_policy_number).
# generally, other PATCH requests are done by the embed and should be scoped to the entire application.
# however, policy bind requests may be outside the embed and, if so, should be scoped to the policy.
@router.patch("/{uid}")
async def patch_policy(
    uid: str,
    policy: pol.PatchPolicyDTO,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["patch:policy"],
            required_claims=["applicationUID"],
        )
    ),
) -> pol.PolicyResponseDTO:
    authorized_uids = await pol.get_policy_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to policyUID {uid} from path parameter",
        )
    if policy.is_only_policy_number:
        # TODO SOON we need a manual workaround for this case
        # or automated in another way from re-submitting the quote
        # because by this point the insured has *already purchased*!
        # BUT no matter what we do update our database with the policy number:
        await pol.update_policy_number(uid, policy.policy_number)
        policy.add_uid(uid)
        partial_policy = await pol.Policy.from_dto(policy)
    else:
        policy.add_uid(uid)
        partial_policy = await pol.Policy.from_dto(policy)
        await partial_policy.update_policy_quote_defaults()
        await partial_policy.update_db()
    await partial_policy.update_from_db()
    response = partial_policy.to_dto()
    return response


# @router.delete("/{uid}")
# async def delete_policy(uid: str):
#     # TODO stub function for deleting a policy
#     # remember to mark the application as needing refreshed quotes
#     # remember to delete the policy from the "pleaseVerify" dictionary of the application, if applicable
#     return
