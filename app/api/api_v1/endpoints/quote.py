from fastapi import APIRouter
from app.utils import io
from ..models import quote as qt, application as app

router = APIRouter()


@router.get("/{uid}")
async def get_quote(uid: str) -> qt.QuoteResponseDTO:
    # we hydrate the application first so that the quote has a parent
    # we will need things like the policy information when we re-submit the quote
    application_uid = await qt.get_application_uid_from_quote_uid(uid)
    application = await app.Application.from_uid(application_uid)
    quote = application.get_quote(uid)
    connector_class = io.get_class(
        f"..models.providers.{quote.parameters.provider_short_name}.Connector"
    )
    connector = await connector_class.from_quote(quote)
    await connector.get_quote()
    await connector.update_object(quote)
    await quote.update_db()
    response = quote.to_dto()
    return response
