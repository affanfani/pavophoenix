import os

from fastapi import APIRouter, HTTPException, status  # , Depends, HTTPException
from fastapi.responses import Response, JSONResponse

from ..models import quote as qt
from ..models.application import Application
from ..models.systems import testing

from app.utils import signature, logging

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

router = APIRouter()


@router.post("/", include_in_schema=False)
@router.post("", include_in_schema=False)
async def accept_offer_no_path_parameters(uid_dict: dict[str, str]):
    """
    Workaround for Dais not yet supporting path parameters.
    Since Dais does not support JWTs, we're ripping out JWT checking for this endpoint for now.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"

    uid = uid_dict["uid"]
    insured_state_code = await qt.get_insured_state_code(uid)
    agency_name = await qt.get_agency(uid)
    logger.info(f"Insured state code for signature: {insured_state_code}")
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
    broker_email = record["broker_signature_email"]
    insured_email = record["insured_contact"]["email"]
    
    application_uid = await qt.get_application_uid_from_quote_uid(uid)

    await Application.update_status(application_uid, "quoteAccepted")
    
    #await signature.send_signing_invites(
    #    quote_id=uid,
    #    signer1_email=insured_email,
    #    signer2_email=broker_email,
    #    pdf_url=agreement_url,
    #    provider_short_code=record["provider_short_name"],
    #    state_code=insured_state_code,
    #    agency_name=agency_name,
    #)
    await qt.mark_quote_accepted(uid)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{uid}")
@router.post("/{uid}/")
async def accept_offer(
    uid: str,
):

    insured_state_code = await qt.get_insured_state_code(uid)
    logger.info(f"Insured state code for signature: {insured_state_code}")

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
    broker_email = record["broker_signature_email"]
    insured_email = record["insured_contact"]["email"]

    application_uid = await qt.get_application_uid_from_quote_uid(uid)

    await Application.update_status(application_uid, "quoteAccepted")

    #await signature.send_signing_invites(
    #    quote_id=uid,
    #    signer1_email=insured_email,
    #    signer2_email=broker_email,
    #    pdf_url=agreement_url,
    #    provider_short_code=record["provider_short_name"],
    #    state_code=insured_state_code,
    #)
    await qt.mark_quote_accepted(uid)

    return JSONResponse(
        status_code=status.HTTP_200_OK, content={"pdf_url": agreement_url}
    )
