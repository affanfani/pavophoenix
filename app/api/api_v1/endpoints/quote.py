from fastapi import APIRouter
from app.utils import io
from ..models import quote as qt

router = APIRouter()


@router.get("/{uid}")
async def get_quote(uid: str) -> qt.QuoteResponseDTO:
    quote = qt.Quote.from_uid(uid)
    connector_class = io.get_class(
        f"models.providers.{quote.parameters.provider_short_name}.Connector",
        leading_dots=2,
    )
    connector = await connector_class.from_quote(quote)
    await connector.get_quote()
    connector.update_quote(quote)
    await quote.update_db()
    quote_response = quote.to_dto()
    return quote_response
