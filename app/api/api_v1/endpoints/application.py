import asyncio
import time

from fastapi import APIRouter, HTTPException, Depends
from fastapi.params import Body
from fastapi.security import HTTPBearer
from aws_lambda_powertools import Metrics, Logger, Tracer

from app.api.api_v1.models.systems.fp import NotFoundError

from ..middleware.jwt import JWT, assert_access_conditions, verify_token
from ..models import application as app, quote as qt, quote_parameters as qp
from app.utils import io


# Initializing Bearer scheme
security = HTTPBearer()

# Set up logger
logger = Logger(level="INFO")
metrics = Metrics()

router = APIRouter()


@router.post("/")
async def post_application(
    application: app.NewApplicationDTO = Body(...),
    token=Depends(verify_token)  # Use the token verification dependency
    # jwt=Depends(
    #     assert_access_conditions(
    #         required_scopes=["post:application"],
    #         required_claims=["agencyUID", "insuredEmail"],
    #     )
    # ),
) -> app.ApplicationResponseDTO:
    start_time = time.time()
    # if (jwt.agencyUID != application.agency_uid) or (
    #     jwt.insuredEmail != application.insured.contact.email
    # ):
    #     raise HTTPException(
    #         status_code=401,
    #         detail=f"agency UID and insured email in JWT ({jwt.agencyUID} and {jwt.insuredEmail}) "
    #         f"do not match those in JSON body ({application.agency_uid} and {application.insured.contact.email})",
    #     )

    response_with_capital_first = await help_post_application(application, start_time)
    return response_with_capital_first


@router.post("/raw")
async def post_application_raw(
    application: app.NewApplicationDTO,
) -> app.ApplicationResponseDTO:
    start_time = time.time()

    response_with_capital_first = await help_post_application(application, start_time)
    return response_with_capital_first


async def help_post_application(
    application: app.NewApplicationDTO,
    start_time,
) -> app.ApplicationResponseDTO:
    logger.info("Received new application:")
    logger.info(application)

    new_application = await create_application_object(application)
    logger.info("Created new application object:")
    logger.info(new_application)

    await generate_quotes_for_application(new_application)
    logger.info("Generated quotes for application:")
    logger.info(new_application.quotes)

    await save_application_to_db(new_application)
    logger.info("Saved application to database")

    await process_quotes(new_application)

    response = create_response(new_application)
    logger.info("Created response object:")
    logger.info(response)

    elapsed_time = time.time() - start_time
    logger.info(f"Endpoint took {elapsed_time} seconds to process the request.")
    response_with_capital_first = app.order_application_dto_quotes_by_provider_capital(
        response
    )

    return response_with_capital_first


@router.get("/{uid}")
async def get_application(
    uid: str,
    # jwt=Depends(
    #     assert_access_conditions(
    #         required_scopes=["get:application"],
    #         required_claims=["applicationUID"],
    #     )
    # ),
):
    # if jwt.applicationUID != uid:
    #     raise HTTPException(
    #         status_code=401,
    #         detail=f"application UID in JWT ({jwt.applicationUID}) "
    #         f"does not match the JSON body ({uid})",
    #     )

    application = await app.Application.from_uid(uid)

    # Assert that the provider_short_code on the application is the same as provided in the jwt
    # assert_issuer_matches_application_partner(application, jwt)

    response_with_capital_first = await help_get_application(application)
    return response_with_capital_first


@router.post("/raw/{uid}")
async def get_application_raw(uid: str):
    application = await app.Application.from_uid(uid)

    response_with_capital_first = await help_get_application(application)
    return response_with_capital_first


async def help_get_application(
    application: app.Application,
) -> app.ApplicationResponseDTO:
    # TODO MEDIUM-PRIORITY should an async loop be done any differently?
    if application.quotes:
        for quote in application.quotes:
            if not quote.refreshed:
                try:
                    connector_class = io.get_class(
                        f"..models.providers.{quote.parameters.provider_short_name}.Connector"
                    )
                    connector = await connector_class.from_quote(quote)
                    await connector.get_quote()
                    await connector.update_object(quote)
                    await quote.update_db()
                except NotFoundError as e:
                    logger.error(f"Quote processing failed with NotFoundError: {e}")

    response = application.to_dto()
    response_with_capital_first = app.order_application_dto_quotes_by_provider_capital(
        response
    )

    return response_with_capital_first


def assert_issuer_matches_application_partner(application: app.Application, jwt: JWT):
    # We throw an unauthorised error if this fails.
    # We do this because we want to make sure that the application is being accessed by the correct issuer.
    if application.partner_uid != jwt.iss:
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
        )


async def create_application_object(application_dto):
    new_application = await app.Application.from_dto(application_dto)
    return new_application


async def generate_quotes_for_application(new_application):
    new_application.quotes = []
    async for quote_params in qp.generate_quote_parameters(new_application):
        quote = qt.Quote.from_application(new_application, quote_params=quote_params)
        new_application.quotes.append(quote)
    return new_application


async def save_application_to_db(new_application):
    await new_application.save_to_db()


async def process_quote(quote):
    # app.api.api_v1.models.systems.fp.NotFoundError can be expected.
    # Wrap the below code to catch this error gracefully so as to not halt execution and log it out instead.

    start_quote_time = time.time()
    logger.info(f"Processing quote: {quote}")

    try:
        connector_class = io.get_class(
            f"..models.providers.{quote.parameters.provider_short_name}.Connector"
        )
        logger.info(f"Retrieved connector class: {connector_class}")

        connector = await connector_class.from_quote(quote)
        logger.info(f"Created connector object: {connector}")

        await connector.get_quote()
        logger.info("Retrieved quote data from provider")

        await connector.update_object(quote)
        logger.info("Updated quote object with provider data")

        await quote.update_db()
    except NotFoundError as e:
        logger.error(f"Quote processing failed with NotFoundError: {e}")
        # Delete the quote here
        # await delete_quote(quote)
        # Remove the quote from the application
        # Assuming there's a method in the Application class to remove a quote
        # if quote._parent:
        #     quote._parent.remove_quote(quote)
        return  # Exit the function after handling the error

    end_quote_time = time.time()
    logger.info(f"Processing quote took {end_quote_time - start_quote_time} seconds")


async def process_quotes(new_application):
    await asyncio.gather(*(process_quote(quote) for quote in new_application.quotes))


def create_response(new_application):
    response = new_application.to_dto()
    return response
