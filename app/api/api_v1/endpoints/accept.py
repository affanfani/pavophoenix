from fastapi import APIRouter, status
from fastapi.responses import Response

from app.api.api_v1.models.quote import Quote, mark_quote_accepted
from app.utils import io

router = APIRouter()


@router.post("/{uid}")
async def accept_quote(uid: str):
    # BENJAMIN commented this out as it was bricked and i just wanted to work on the signature thing for now anyways
    # await mark_quote_accepted(uid)

    # Get the quote by its id
    quote = await Quote.from_uid(uid)
    print("quote found",quote)
    print("shorty", quote.parameters["provider_short_name"])
    short_name = quote.parameters["provider_short_name"]
    connector_class = io.get_class(
        f"..models.providers.{short_name}.Connector"
    )
    print(f"Retrieved connector class: {connector_class}")

    connector = await connector_class.from_quote(quote)


    # Get the url of the document we want to sign



    # Prefil the brokers printed signature. - need to ask katie where exactly this goes.

    # TODO!! JONAH add your awesome signature flow code here
    # (or refer to it from elsewhere, of course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
