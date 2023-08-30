from aws_lambda_powertools import Logger, Metrics, Tracer
from fastapi import APIRouter, Depends, HTTPException

from ..models import quote as qt, application as app
from ..middleware.jwt import JWT, assert_access_conditions
from app.utils import io

router = APIRouter()

logger = Logger(level="INFO")
tracer = Tracer()
metrics = Metrics()


@router.post("/")
async def get_quote_by_post(
    uid_dict: dict[str, str],
    # NOTE this is only a POST request because it includes the UID in the request body.
    # it only does that as a workaround for Dais not (at time of launch) supporting path parameters.
    # so though it is a POST request, we use the `get:quote` scope.
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["get:quote"],
            required_claims=["applicationUID"],
        )
    ),
) -> qt.QuoteResponseDTO:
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
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to quoteUID {uid} in JSON request",
        )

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
async def get_quote(
    uid: str,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["get:quote"],
            required_claims=["applicationUID"],
        )
    ),
) -> qt.QuoteResponseDTO:
    authorized_uids = await qt.get_quote_uids_from_application_uid(jwt.applicationUID)
    if uid not in authorized_uids:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not correspond to quoteUID {uid} from path parameter",
        )

    # we hydrate the application first so that the quote has a parent
    # we will need things like the policy information when we re-submit the quote
    application_uid = await qt.get_application_uid_from_quote_uid(uid)
    application = await app.Application.from_uid(application_uid)

    # if application.partner_uid != jwt.iss:
    #     raise ValueError("JWT issuer does not match application partner")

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
async def get_quotes_by_application_uid(
    uid: str,
    jwt=Depends(
        assert_access_conditions(
            required_scopes=["get:quote"],
            required_claims=["applicationUID"],
        )
    ),
) -> object:
    if uid != jwt.applicationUID:
        raise HTTPException(
            status_code=401,
            detail=f"applicationUID {jwt.applicationUID} in JWT "
            f"does not match path parameter ({uid})",
        )

    quotes = await qt.get_quotes_by_application_uid(uid)
    return quotes


def assert_issuer_matches_quote_partner(jwt: JWT, quote: qt.Quote):
    if jwt.iss != quote.parameters.quote_partner:
        raise ValueError("JWT issuer does not match quote partner")
