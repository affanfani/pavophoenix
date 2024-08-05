import asyncio
import time
import os

from fastapi import APIRouter, HTTPException, Depends, Query, Body, status 
from fastapi.params import Body
from fastapi.security import HTTPBearer
from fastapi.responses import Response
from typing import Optional
from aws_lambda_powertools import Metrics, Tracer

from app.api.api_v1.models.systems.fp import NotFoundError

from .bodydata.request.application import ApplicationRequest

from ..models import application as app, quote as qt, quote_parameters as qp, policy as pol, fee as fee
#from ..models.finance_agreement import FinanceAgreement
from app.utils import io, logging

from ..api_router import RouterWrapper


# Initializing Bearer scheme
security = HTTPBearer()

# Set up logger
logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))
metrics = Metrics()

router = APIRouter()
wrapper = RouterWrapper(router)


@router.post("/")
@router.post("")
async def post_application(
    application: app.NewApplication = Body(...),
) -> app.ApplicationResponse:
    start_time = time.time()

    new_application = await convert_new_application(application)

    response_with_capital_first = await help_post_application(new_application, start_time)
    
    logger.info(f"Post Application Response: {response_with_capital_first}")
    return response_with_capital_first


@router.post("/raw", include_in_schema=False)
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

    if (application.is_endorsement):

        endorsement = app.NewEndorsementDTO(
            uid=application.uid,
            partner_uid=application.partner_uid,
            agency_uid=application.agency_uid,
            is_endorsement=application.is_endorsement,
            is_cancellation=application.is_cancellation,
            policies=application.policies,
            fees=application.fees,
            custom_guid=application.custom_guid
        )
        
        new_policies = await save_endorsement_to_db(endorsement)
        logger.info("Saved application to database")

        endorsement.policies = new_policies
        response = await create_endorsement_response(endorsement)
        logger.info("Created response object:")
        logger.info(response)

    else:
        
        if not application.type:
            raise HTTPException(status_code=422, detail=[
                {
                    "loc": ["body", "type"],
                    "msg": "field required",
                    "type": "value_error.missing"
                }
            ])
        
        if not application.insured:
            raise HTTPException(status_code=422, detail=[
                {
                    "loc": ["body", "insured"],
                    "msg": "field required",
                    "type": "value_error.missing"
                }
            ])

        new_application = await create_application_object(application)
        logger.info("Created new application object:")
        logger.info(new_application)

        await generate_quotes_for_application(new_application)
        logger.info("Generated quotes for application:")
        logger.info(new_application.quotes)

        await save_application_to_db(new_application)
        logger.info("Saved application to database")

        await process_quotes(new_application)
        logger.info("Quotes processed for application:")

        response = create_response(new_application)
        logger.info("Created response object:")
        logger.info(response)

        response = await convert_application_response(response)

        response = app.order_application_dto_quotes_by_provider_capital(
            response
        )
    
    elapsed_time = time.time() - start_time
    logger.info(f"Endpoint took {elapsed_time} seconds to process the request.")

    return response

@router.patch("/")
@router.patch("")
async def patch_application(
    application: app.PatchApplication = Body(...),
) -> app.ApplicationResponse:
    start_time = time.time()

    #await check_patch_application(application)

    patch_application = await convert_patch_application(application)

    response = await help_patch_application(patch_application, start_time)
    return response

#async def check_patch_application(application: app.PatchApplicationDTO):
    # Check if application has finance agreement with signatures.
    # This means a finance agreement not in status "created".
    # If so, raise an exception.
#    agreement = await FinanceAgreement.get_agreement_by_applicationid(application.uid)
#    if agreement and agreement["status"] != "created":
#        raise HTTPException(status_code=422, detail=[
#            {
#                "loc": ["body", "uid"],
#                "msg": "Application already has finance agreement with signature(s)",
#                "type": "value_error"
#            }
#        ])

async def help_patch_application(
    application: app.PatchApplicationDTO,
    start_time,
) -> app.ApplicationResponseDTO:
    logger.info("Received patch application")
    
    patch_application = await create_application_object(application)
    logger.info("Created new application object")
    logger.info(patch_application)

    db_application = await app.Application.from_uid(patch_application.uid)
    if db_application.status != "created":
        raise HTTPException(status_code=422, detail=[
            {
                "loc": ["body", "uid"],
                "msg": "Application already has an Accepted Quote",
                "type": "value_error"
            }
        ])

    await generate_quotes_for_application(patch_application)
    logger.info("Generated quotes for application")
    
    await update_application_to_db(patch_application)
    logger.info("Updated application to database")

    await process_quotes(patch_application)
    logger.info("Quotes processed for application")

    response = create_response(patch_application)
    logger.info("Created response object")
    
    await delete_previous_data(patch_application, start_time)
    logger.info("Previous data deleted for application:")
    
    elapsed_time = time.time() - start_time
    logger.info(f"Endpoint took {elapsed_time} seconds to process the request.")

    response = await convert_application_response(response)

    return response

@router.patch("/status/")
@router.patch("/status")
async def patch_application(
    status_data: app.PatchApplicationStatus = Body(...),
):
    start_time = time.time()

    await app.Application.update_status(status_data.uid, status_data.status)
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{uid}")
@router.get("/{uid}/")
async def get_application(
    uid: Optional[str] = Query(None, title="The Application UID"),
    request_data: Optional[ApplicationRequest] = Body(default=None),
):
    application = await app.Application.from_uid(uid)

    if request_data is None:
        data_only = False
    else:
        data_only = request_data.dataOnly

    print("data_only: ", data_only)
    
    response = await help_get_application(application, data_only)

    response = await convert_application_response(response)

    return response


@router.post("/raw/{uid}", include_in_schema=False)
async def get_application_raw(uid: str):
    application = await app.Application.from_uid(uid)

    response_with_capital_first = await help_get_application(application)
    return response_with_capital_first


async def help_get_application(
    application: app.Application,
    data_only: Optional[bool] = False,
) -> app.ApplicationResponseDTO:
    # TODO MEDIUM-PRIORITY should an async loop be done any differently?
    if application.quotes:
        # if a quote has been accepted, only return that quote
        accepted_quote = [quote for quote in application.quotes if quote.accepted]
        if accepted_quote:
            application.quotes = accepted_quote
        elif not data_only:
            # if the request is not for data only, refresh all quotes
            for quote in application.quotes:
                if quote.quote_terms is not None:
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
    
    #if len(response.quotes) == 1:
    #    agreement = await FinanceAgreement.get_agreement_by_quoteid(accepted_quote[0].uid)
    #    response.agreementStatus = agreement["status"]

    response_with_capital_first = app.order_application_dto_quotes_by_provider_capital(
        response
    )
    
    return response_with_capital_first

async def create_application_object(application_dto):

    new_application = await app.Application.from_dto(application_dto)
    return new_application

async def create_endorsement_object(endorsement_dto):

    new_endorsement = await app.Application.from_uid(endorsement_dto.applicatio_uid)
    return new_endorsement

async def generate_quotes_for_application(new_application):
    new_application.quotes = []
    async for quote_params in qp.generate_quote_parameters(new_application):
        quote = qt.Quote.from_application(new_application, quote_params=quote_params)
        new_application.quotes.append(quote)
    return new_application


async def save_application_to_db(new_application):
    await new_application.save_to_db()

async def update_application_to_db(patch_application):
    await patch_application.update_db()

async def save_endorsement_to_db(new_endorsement):
    application_uid = new_endorsement.uid
    new_policies = []
    for policy in new_endorsement.policies:
        policy_result = await pol.save_endorsement(application_uid, policy)
        new_policies.append(policy_result)

    return new_policies
    
async def process_quote(quote, type="New"):
    # app.api.api_v1.models.systems.fp.NotFoundError can be expected.
    # Wrap the below code to catch this error gracefully so as to not halt execution and log it out instead.

    if (type == "New" or quote.quote_terms is not None):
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
            logger.error(f"Quote processing failed for provider {quote.parameters.provider_short_name} with NotFoundError: {e}")
            # Delete the quote here
            # await delete_quote(quote)
            # Remove the quote from the application
            # Assuming there's a method in the Application class to remove a quote
            # if quote._parent:
            #     quote._parent.remove_quote(quote)
            return  # Exit the function after handling the error

        end_quote_time = time.time()
        logger.info(f"Processing quote took {end_quote_time - start_quote_time} seconds")
    else:
        logger.info(f"Skip quote: {quote}")


async def process_quotes(application, type="New"):
    await asyncio.gather(*(process_quote(quote, type) for quote in application.quotes))

async def delete_previous_data(patch_application, start_time):
    await patch_application.delete_previous_data(start_time)

def create_response(new_application):
    response = new_application.to_dto()
    return response

async def create_endorsement_response(new_endorsement):
    response = await app.Application.from_uid(new_endorsement.uid)
    for policy in response.policies:
        policy.fees = await convert_fees(policy.fees, True)
    delattr(response, "quotes")
        
    return response

async def convert_new_application(application) -> app.NewApplicationDTO:
    # Convert the policy fees
    if hasattr(application, "policies"):
        for policy in application.policies:
            if hasattr(policy, "fees"):
                policy.fees = await convert_fees(policy.fees)

    if hasattr(application, "intermediaries"):
        if application.intermediaries is None:
            application.intermediaries = []

    logger.info("Converted new application object:")
    logger.info(application)

    attributes = {
        "partner_uid": application.partner_uid,
        "agency_uid": application.agency_uid,
        "broker_email": application.broker_email if hasattr(application, "broker_email") else None,
        "type": application.type,
        "insured": application.insured if hasattr(application, "insured") else None,
        "carrier": application.carrier if hasattr(application, "carrier") else None,
        "policies": application.policies,
        "fees": application.fees,
        "is_endorsement": application.is_endorsement if hasattr(application, "is_endorsement") else False,
        "broker_signature_email": application.broker_signature_email if hasattr(application, "broker_signature_email") else None,
        "custom_guid": application.custom_guid if hasattr(application, "custom_guid") else None,
    }

    if hasattr(application, "uid") and application.uid is not None:
        attributes["uid"] = application.uid

    if hasattr(application, "intermediaries") and application.intermediaries is not None:
        attributes["intermediaries"] = application.intermediaries

    if hasattr(application, "insured_signature_email") and application.insured_signature_email is not None:
        attributes["insured_signature_email"] = application.insured_signature_email
    
    return app.NewApplicationDTO(**attributes)

async def convert_patch_application(application) -> app.PatchApplicationDTO:
    # Convert the policy fees
    if hasattr(application, "policies"):
        for policy in application.policies:
            if hasattr(policy, "fees"):
                policy.fees = await convert_fees(policy.fees)

    if hasattr(application, "intermediaries"):
        if application.intermediaries is None:
            application.intermediaries = []

    logger.info("Converted new application object:")
    logger.info(application)

    attributes = {
        "uid": application.uid,
        "agency_uid": application.agency_uid,
        "broker_email": application.broker_email if hasattr(application, "broker_email") else None,
        "insured": application.insured,
        "carrier": application.carrier if hasattr(application, "carrier") else None,
        "policies": application.policies,
        "fees": application.fees,
        "broker_signature_email": application.broker_signature_email if hasattr(application, "broker_signature_email") else None,
        "custom_guid": application.custom_guid if hasattr(application, "custom_guid") else None,
    }

    if hasattr(application, "intermediaries") and application.intermediaries is not None:
        attributes["intermediaries"] = application.intermediaries
    
    if hasattr(application, "insured_signature_email") and application.insured_signature_email is not None:
        attributes["insured_signature_email"] = application.insured_signature_email

    if hasattr(application, "abandoned") and application.abandoned is not None:
        attributes["abandoned"] = application.abandoned
    
    return app.PatchApplicationDTO(**attributes)

async def convert_fees(fees, reverse=False):
    logger.info(f"Converting fees: {fees}")
    logger.info(f"Reverse: {reverse}")
    if reverse:
        logger.info("Reversing fees")
        new_fees = {}
        for fee_item in fees:
            if fee_item.type == "Tax or Stamp Fee":
                new_fees["taxStampFee"] =  {"amount": fee_item.amount}
            if fee_item.type == "Policy Fee":
                new_fees["policyFee"] = {"amount": fee_item.amount}
            if fee_item.type == "Broker Fee":
                new_fees["brokerFee"] = {"amount": fee_item.amount}
    else:
        new_fees = []
        if hasattr(fees, "tax_stamp_fee"):
            new_fees.append(
                fee.PolicyLevelFeeRequestDTO(
                    type="Tax or Stamp Fee",
                    amount=fees.tax_stamp_fee.amount
                ))
        if hasattr(fees, "policy_fee"):
            new_fees.append(
                fee.PolicyLevelFeeRequestDTO(
                    type="Policy Fee",
                    amount=fees.policy_fee.amount
                ))
        if hasattr(fees, "broker_fee"):
            new_fees.append(
                fee.PolicyLevelFeeRequestDTO(
                    type="Broker Fee",
                    amount=fees.broker_fee.amount
                ))

    return new_fees

async def convert_application_response(response) -> app.ApplicationResponseDTO:
    
    logger.info("Converting application response object")

    converted_policies = []
    if hasattr(response, "policies"):
        for policy in response.policies:
            if hasattr(policy, "fees"):
                policy.fees = await convert_fees(policy.fees, True)
            converted_policies.append(policy)
    
    response.policies = converted_policies
    logger.info(f"Converted policies: {response.policies}")

    attributes = {
        "uid": response.uid,
        "partner_uid": response.partner_uid,
        "agency_uid": response.agency_uid,
        "broker_email": response.broker_email,
        "type": response.type,
        "insured": response.insured,
        "carrier": response.carrier,
        "policies": response.policies,
        "fees": response.fees,
        "broker_signature_email": response.broker_signature_email,
        "insured_signature_email": response.insured_signature_email,
        "custom_guid": response.custom_guid,
        "quotes": response.quotes,
    }

    if hasattr(response, "status") and response.status is not None:
        attributes["status"] = response.status

    if hasattr(response, "intermediaries") and response.intermediaries is not None:
        attributes["intermediaries"] = response.intermediaries

    logger.info(f"Converted attributes: {attributes}")

    response = app.ApplicationResponseDTO(**attributes)
    
    logger.info(f"Converted application response object: {response}")
    return response
