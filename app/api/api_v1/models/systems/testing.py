import asyncio
import os
import aiohttp
from zeep import AsyncClient, Client, Settings
from zeep.transports import AsyncTransport
from zeep.helpers import serialize_object
from zeep.xsd import SkipValue
from .fp import PatchXml, AuthHeaderDTO


async def get_agreement_request_payload(
    quote_id: str, provider_short_name: str, ga_short_name: str = None
) -> dict:
    auth_headers = await AuthHeaderDTO.from_short_names(
        provider_short_name=provider_short_name, ga_short_name=ga_short_name
    )
    return {"quoteID": quote_id, "_soapheaders": auth_headers.for_xml()}


async def get_agreement(quote_id: str, provider_short_name: str) -> str:
    domain = (
        "uatx5.vertafore.com"
        if provider_short_name == "capital"
        else "secure.financepro.net"
    )
    WSDL_URL = f"https://{domain}/financepro/webservices/QuoteService.asmx?wsdl"

    client = AsyncClient(wsdl=WSDL_URL, plugins=[PatchXml()])
    service = client.bind("QuoteService", "QuoteServiceSoap12")

    request_payload = await get_agreement_request_payload(quote_id)
    response = await service.GetQuoteAgreementURL(**request_payload)
    return serialize_object(response)


# async def main():
#     quote_id = "873146"
#     result = await get_agreement(quote_id)
#     print(result)

# if __name__ == "__main__":
#     asyncio.run(main())
