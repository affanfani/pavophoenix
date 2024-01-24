import json, os
from typing import Optional, Any
from aws_lambda_powertools import Logger
from fastapi import HTTPException
from httpx import ConnectError
from zeep import AsyncClient
from zeep.exceptions import Error
from zeep.helpers import serialize_object
from psycopg.rows import dict_row
from app.api.api_v1.models.base import PatchXml
from app.utils import db
from .fp import AuthHeaderDTO
from .. import quote as qt

logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))

# TODO LOW PRIORITY: work this into the way we do things elsewhere, e.g. fp.py
# TODO HIGHER PRIORITY: this is all completely dependent on FinancePro and needs to be broadened

# bandaid = True sets Capital to the production URL, even in pre-prod
# also set this in ../fp.py (this is a hell of an annoying workaround 🙄)
bandaid = True


async def add_agreement_to_db(
    quote_uid: str,
    verify_first: bool = True,
    stop_if_accepted: bool = False,
    return_db_record: bool = False,
) -> Optional[qt.Agreements]:
    record = await get_record_for_agreement(quote_uid)

    # We are going to retrieve relevant signature fields from the SIGNATURE_FIELDS_BY_PROVIDER map.
    # We want to handle an error gracefully thoguh such as if the lookup happens with a key that doesn't exist.
    # We will use the get method on the dictionary and pass in a default value of None.
    # If the key doesn't exist we raise an error

    if verify_first:
        existing_agreement = get_existing(record, stop_if_accepted=stop_if_accepted)
        if existing_agreement:
            return record if return_db_record else existing_agreement

    agreement_url = await get_agreement_url(**record)
    agreements = {"unsigned": {"url": agreement_url}}

    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                update funnel.quote
                set agreements = %(agreements)s
                    , agreements_refreshed = True
                where quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid, "agreements": json.dumps(agreements)},
            )
            await connection.commit()
    if return_db_record:
        # NOTE a bit of a cheat; we didn't pull these from the DB to verify
        # but this is what they should reflect after the update query above
        record["agreements"] = agreements
        record["agreements_refreshed"] = True
        return record
    return qt.Agreements(**agreements)


async def get_record_for_agreement(quote_uid: str):
    assert quote_uid is not None, "have quote UID"
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                # TODO LOW PRIORITY this is a better order, in the DB and classes
                # errored before declined
                """
                select qt.quote_uid
                    , qt.errored
                    , qt.declined
                    , qt.refreshed
                    , qt.verified
                    , qt.please_verify
                    , qt.agreements_refreshed
                    , qt.accepted
                    , qt.external_identifiers ->> 'QuoteID'             as quote_id
                    , qt.quote_parameters     ->> 'provider_short_name' as provider_short_name
                    , ga.short_name                                     as ga_short_name
                    , qt.agreements
                    , insd.contact as insured_contact
                    , agcy.contact as agency_contact
                    , app.broker_signature_email
                    , app.insured_signature_email
                from funnel.quote qt
                    left join funnel.application app
                        on qt.application_uid = app.application_uid
                    left join reference.insured insd
                        on app.insured_uid = insd.insured_uid
                    left join reference.agency agcy
                        on app.agency_uid = agcy.agency_uid
                    left join reference.general_agency ga
                        on agcy.ga_uid = ga.ga_uid
                where qt.quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            record = await cursor.fetchone()
            assert record is not None, "quote exists"
            return record


def get_existing(
    record: dict[str, Any],
    stop_if_accepted: bool = False,
) -> Optional[qt.Agreements]:
    if record["errored"]:
        raise HTTPException(
            status_code=400,
            detail=f"quote {record['quote_uid']} was never successfully returned from the provider; it encountered an error.",
        )
    if record["declined"]:
        raise HTTPException(
            status_code=400,
            detail=f"quote {record['quote_uid']} was declined by the provider.",
        )
    if not record["refreshed"]:
        raise HTTPException(
            status_code=400, detail=f"first call GET /quote/{record['quote_uid']}"
        )
    if not record["verified"]:
        verification_message = ["first verify the quote"]
        if record["please_verify"]:
            verification_message.append(
                ";".join(
                    [
                        f"PATCH {endpoint} to verify {json.dumps(fields)}"
                        for endpoint, fields in record["please_verify"].items()
                    ]
                )
            )
        raise HTTPException(status_code=400, detail=": ".join(verification_message))
    if record["accepted"] and stop_if_accepted:
        raise HTTPException(
            status_code=400,
            detail=f"quote {record['quote_uid']} has already been accepted.",
        )
    if record["agreements_refreshed"]:
        return qt.Agreements(**record["agreements"])
    else:
        return


async def get_agreement_url(
    quote_id: str, provider_short_name: str, ga_short_name: str = None, *args, **kwargs
) -> str:
    WSDL_URL = (
        "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"
    )
    if (
        provider_short_name == "capital"
        and os.environ.get("ENV") != "stg"
        and not bandaid
    ):
        WSDL_URL = preprod(WSDL_URL)

    try:
        client = AsyncClient(wsdl=WSDL_URL, plugins=[PatchXml()])
        service = client.bind("QuoteService", "QuoteServiceSoap12")

        request_payload = await get_agreement_request_payload(
            quote_id,
            provider_short_name=provider_short_name,
            ga_short_name=ga_short_name,
        )
        logger.debug(
            f"provider {provider_short_name}: SOAP request URL for premium finance agreement: {WSDL_URL}"
        )
        logger.debug(
            f"provider {provider_short_name}: SOAP request body for premium finance agreement: {request_payload}"
        )
        response = await service.GetQuoteAgreementURL(**request_payload)
    except ConnectError as ce:
        # Internal detailed log
        logger.exception(
            "provider {provider_short_name}: SOAP request for premium finance agreement failed",
            exc_info=ce,
        )
        raise HTTPException(status_code=503, detail="Service unavailable") from ce
    except Error as ze:
        raise HTTPException(status_code=500, detail="SOAP request failed") from ze

    url = serialize_object(response)
    logger.debug(
        f"provider {provider_short_name}: premium finance agreement URL returned: {url}"
    )
    # NOTE: this had to be fixed early on because Capital's pre-prod environment was returning agreement URLs for their prod environment
    fixed_url = (
        preprod(url)
        if provider_short_name == "capital"
        and os.environ.get("ENV") != "stg"
        and not bandaid
        else url
    )
    logger.debug(
        f"provider {provider_short_name}: premium finance agreement URL, edited: {fixed_url}"
    )
    return fixed_url


async def get_agreement_request_payload(
    quote_id: str, provider_short_name: str, ga_short_name: str = None
) -> dict:
    auth_headers = await AuthHeaderDTO.from_short_names(
        provider_short_name=provider_short_name, ga_short_name=ga_short_name
    )
    return {"quoteID": quote_id, "_soapheaders": {"AuthHeader": auth_headers.for_xml()}}


def preprod(url: str) -> str:
    return url.replace("secure.financepro.net", "uatx5.vertafore.com")
