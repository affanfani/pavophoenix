import os

from aws_lambda_powertools import Metrics, Tracer
from fastapi import APIRouter  # , Depends, HTTPException

from ..models import quote as qt, application as app

from app.utils import io, logging

router = APIRouter()

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))
metrics = Metrics()


@router.post("/", include_in_schema=False)
@router.post("", include_in_schema=False)
async def get_quote_by_post(
    uid_dict: dict[str, str],
    # NOTE this is only a POST request because it includes the UID in the request body.
    # it only does that as a workaround for Dais not (at time of launch) supporting path parameters.
    # so though it is a POST request, we use the `get:quote` scope.
) -> qt.QuoteResponseDTO:
    """
    Workaround for Dais not yet supporting path parameters.
    Since Dais does not support JWTs, we're ripping out JWT checking for this endpoint for now.
    """
    assert isinstance(uid_dict, dict), "request is a dictionary"
    assert "uid" in uid_dict, "request dict includes UID"

    uid = uid_dict["uid"]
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


@router.get("/{uid}")
@router.get("/{uid}/")
async def get_quote(
    uid: str,
) -> qt.QuoteResponseDTO:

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


# Get quotes by application uuid.
@router.get("/application/{uid}")
@router.get("/application/{uid}/")
async def get_quotes_by_application_uid(
    uid: str,
) -> object:

    quotes = await qt.get_quotes_by_application_uid(uid)
    # filter to avoid any that have verified = False
    quotes = [quote for quote in quotes if quote.verified]
    return quotes