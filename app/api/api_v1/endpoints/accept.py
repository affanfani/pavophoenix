from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.responses import Response, JSONResponse

from ..models import quote as qt
from ..models.systems import testing
from ..middleware.jwt import assert_access_conditions
from app.utils import signature

router = APIRouter()


@router.post("/")
async def accept_offer_no_path_parameters(
    uid_dict: dict[str, str],
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["post:quote"],
            required_claims=["applicationUID"],
        )
    ),
):
    """
    Workaround for Dais not yet supporting path parameters.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"

    uid = uid_dict["uid"]
    authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT does not correspond "
            f"to quoteUID {uid} in JSON request",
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
    )
    await qt.mark_quote_accepted(uid)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{uid}")
async def accept_offer(
    uid: str,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["post:quote"],
            required_claims=["applicationUID"],
        )
    ),
):
    authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to quoteUID {uid} from path parameter",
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
    )
    await qt.mark_quote_accepted(uid)

    return JSONResponse(
        status_code=status.HTTP_200_OK, content={"pdf_url": agreement_url}
    )
