from fastapi import APIRouter, status  # , Depends, HTTPException
from fastapi.responses import Response

from ..models import application as app

# from ..middleware.jwt import assert_access_conditions

router = APIRouter()


@router.post("/{uid}")
async def abandon_application(
    uid: str,
    ## NOTE we are making this a separate scope from post:application for submitting applications.
    ## when abandoning an application, we will likely want to scope the JWT to just that application.
    ## when submitting an application, there is no application_uid to put in the JWT!
    # jwt=Depends(
    #     assert_access_conditions(
    #         required_scopes=["post:abandon_application"],
    #         required_claims=["applicationUID"],
    #     )
    # ),
):
    # if uid != jwt.applicationUID:
    #     raise HTTPException(
    #         status_code=401,
    #         detail=f"applicationUID {jwt.applicationUID} in JWT "
    #         f"does not match path parameter ({uid})",
    #     )

    await app.mark_application_abandoned(uid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
