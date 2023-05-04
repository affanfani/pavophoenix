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

    agreement = await get_agreement(873146)
    print(agreement)
    # Get the quote by its id
    # quote = await Quote.from_uid(uid)
    # short_name = quote.parameters["provider_short_name"]
    # connector_class = io.get_class(f"..models.providers.{short_name}.Connector")

    # # Get application from uid
    # application_uid = await get_application_uid_from_quote_uid(uid)
    # agency_uid = get_agency_uid_from_application_uid(application_uid)
    # quote.agency_uid = agency_uid
    # await get_agreement("qt_2PDw1qgxhTxcrE4DFcBCXo00DvV")
    # connector = await connector_class.from_quote(quote)


    # Get the url of the document we want to sign

    # Prefil the brokers printed signature. - need to ask katie where exactly this goes.

    # TODO!! JONAH add your awesome signature flow code here
    # (or refer to it from elsewhere, of course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
