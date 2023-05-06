from fastapi import APIRouter, status
from fastapi.responses import Response
from ..models import application as app, quote as qt
from ..models.systems import testing

# JONAH stylistically I really do like the imports above,
# simpler (fewer!), better relative paths (for anything within v1)
# and then write qualified references like
#   app.Application
#   app.get_agency_uid_from_application_uid
#   qt.Quote
#   qt.get_application_uid_from_quote_uid
#   qt.mark_quote_accepted


router = APIRouter()


@router.post("/{uid}")
async def accept_quote(uid: str):
    # BENJAMIN commented this out as it was bricked and i just wanted to work on the signature thing for now anyways
    # await mark_quote_accepted(uid)

    # Get external quote ID from internal quote ID
    # Note currently we store the wrong ID in the database so this wont actually work

    external_quote_id = 873146

    # agreement_url = await testing.get_agreement(873146)

    # Insured is from insured.contact.email

    # Broker is the same as agent or agency, it's all a bit weird like that, so find that at agency.contact.email.

    # And for names go to .contact.name for each.

    broker_email = await qt.get_broker_email_for_quote_uid(
        "qt_2PMpa0EMJ0UdAiUZvzigaAgJHJJ"
    )
    print(broker_email)
    # insured_email = await qt.get_insured_email_for_quote_uid(uid)
    insured_email = await qt.get_insured_email_for_quote_uid(
        "qt_2PMpa0EMJ0UdAiUZvzigaAgJHJJ"
    )
    # TODO Benjamin please clarify who goes when and where we get these from. We might have covered this but my brain is angry and doesn't want to think
    signee_1_email = broker_email
    signee_2_email = insured_email

    # Save the agreement URL to the database and mark as unsigned
    # We will know its signed based on an endpoint i will build for their webhook to hit later on.

    # send_agreement_to_signees(agreement_url, signee_1_email, signee_2_email)

    # TODO!! JONAH add your awesome signature flow code here
    # (or refer to it from elsewhere, of course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
