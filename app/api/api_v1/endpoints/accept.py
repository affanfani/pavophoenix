from fastapi import APIRouter, status
from fastapi.responses import Response
from app.utils import signature
from ..models import quote as qt
from ..models.systems import testing

router = APIRouter()


@router.post("/{uid}")
async def accept_quote(uid: str):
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
