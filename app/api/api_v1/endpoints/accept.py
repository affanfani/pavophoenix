from fastapi import APIRouter, status
from fastapi.responses import Response
from app.api.api_v1.models.application import Application, get_agency_uid_from_application_uid

from app.api.api_v1.models.quote import Quote, get_application_uid_from_quote_uid, mark_quote_accepted
from app.api.api_v1.models.systems.testing import get_agreement
from app.utils import io

router = APIRouter()


@router.post("/{uid}")
async def accept_quote(uid: str):
    # BENJAMIN commented this out as it was bricked and i just wanted to work on the signature thing for now anyways
    # await mark_quote_accepted(uid)

    # Get external quote ID from internal quote ID
    # Note currently we store the wrong ID in the database so this wont actually work

    external_quote_id = 873146

    agreement_url = await get_agreement(873146)

    broker_email = "Placeholder" 
    insured_email = "Placeholder" 

    # TODO Benjamin please clarify who goes when and where we get these from. We might have covered this but my brain is angry and doesn't want to think
    signee_1_email = broker_email
    signee_2_email = insured_email
    
    # Save the agreement URL to the database and mark as unsigned
    # We will know its signed based on an endpoint i will build for their webhook to hit later on.

    # send_agreement_to_signees(agreement_url, signee_1_email, signee_2_email)

    # TODO!! JONAH add your awesome signature flow code here
    # (or refer to it from elsewhere, of course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
