from fastapi import APIRouter, HTTPException, status  # , Depends, HTTPException
from fastapi.responses import Response, JSONResponse

from ..models import quote as qt
from ..models.systems import testing

# from ..middleware.jwt import assert_access_conditions
from app.utils import signature

router = APIRouter()


@router.post("/")
async def accept_offer_no_path_parameters(uid_dict: dict[str, str]):
    """
    Workaround for Dais not yet supporting path parameters.
    Since Dais does not support JWTs, we're ripping out JWT checking for this endpoint for now.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"

    uid = uid_dict["uid"]
    insured_state_code = await qt.get_insured_state_code(uid)
    print("Insured state code for signature:", insured_state_code)
    # Throw error if no state code found.
    if insured_state_code is None:
        raise HTTPException(
            status_code=400,
            detail=f"quote {uid} has no state code",
        )
    record = await testing.add_agreement_to_db(
        uid, stop_if_accepted=True, return_db_record=True
    )
    agreement_url = record["agreements"]["unsigned"]["url"]
    broker_email = record["agency_contact"]["email"]
    insured_email = record["insured_contact"]["email"]
    await signature.send_signing_invites(
        signer1_email=insured_email,
        signer2_email=broker_email,
        pdf_url=agreement_url,
        provider_short_code=record["provider_short_name"],
        state_code=insured_state_code,
    )
    await qt.mark_quote_accepted(uid)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{uid}")
async def accept_offer(
    uid: str,
    # jwt=Depends(
    #     assert_access_conditions(
    #         required_scopes=["post:quote"],
    #         required_claims=["applicationUID"],
    #     )
    # ),
):
    # authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    # if uid not in authorized_uids:
    #     raise HTTPException(
    #         status_code=401,
    #         detail=f"applicationUID {jwt.applicationUID} in JWT "
    #         f"does not correspond to quoteUID {uid} from path parameter",
    #     )

    insured_state_code = await qt.get_insured_state_code(uid)
    print("Insured state code for signature:", insured_state_code)

    # Throw error if no state code found.
    if insured_state_code is None:
        raise HTTPException(
            status_code=400,
            detail=f"quote {uid} has no state code",
        )

    record = await testing.add_agreement_to_db(
        uid, stop_if_accepted=True, return_db_record=True
    )
    agreement_url = record["agreements"]["unsigned"]["url"]
    broker_email = record["agency_contact"]["email"]
    insured_email = record["insured_contact"]["email"]
    await signature.send_signing_invites(
        signer1_email=insured_email,
        signer2_email=broker_email,
        pdf_url=agreement_url,
        provider_short_code=record["provider_short_name"],
        state_code=insured_state_code,
    )
    await qt.mark_quote_accepted(uid)

    return JSONResponse(
        status_code=status.HTTP_200_OK, content={"pdf_url": agreement_url}
    )
