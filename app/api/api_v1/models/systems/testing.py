import json
from zeep import AsyncClient
from zeep.helpers import serialize_object
from psycopg.rows import dict_row
from app.utils import db
from ..base import FixJSON
from .fp import PatchXml, AuthHeaderDTO

# TODO LOW PRIORITY: work this into the way we do things elsewhere, e.g. fp.py


async def add_agreement_to_db(quote_uid: str):
    async with db.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select qt.quote_uid
                    , qt.external_identifiers ->> 'QuoteID'             as quote_id
                    , qt.quote_parameters     ->> 'provider_short_name' as provider_short_name
                    , ga.short_name                                     as ga_short_name
                    , qt.agreements
                from funnel.quote qt
                    left join funnel.application app
                        on qt.application_uid = app.application_uid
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
            agreement_url = await get_agreement(**record)
            agreements = {"unsigned": {"url": agreement_url}}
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
    return


async def get_agreement(
    quote_id: str, provider_short_name: str, ga_short_name: str = None, *args, **kwargs
) -> str:
    domain = (
        "uatx5.vertafore.com"
        if provider_short_name == "capital"
        else "secure.financepro.net"
    )
    WSDL_URL = f"https://{domain}/financepro/webservices/QuoteService.asmx?wsdl"

    client = AsyncClient(wsdl=WSDL_URL, plugins=[PatchXml()])
    service = client.bind("QuoteService", "QuoteServiceSoap12")

    request_payload = await get_agreement_request_payload(
        quote_id, provider_short_name=provider_short_name, ga_short_name=ga_short_name
    )
    response = await service.GetQuoteAgreementURL(**request_payload)
    url = serialize_object(response)
    return url


async def get_agreement_request_payload(
    quote_id: str, provider_short_name: str, ga_short_name: str = None
) -> dict:
    auth_headers = await AuthHeaderDTO.from_short_names(
        provider_short_name=provider_short_name, ga_short_name=ga_short_name
    )
    return {"quoteID": quote_id, "_soapheaders": {"AuthHeader": auth_headers.for_xml()}}
