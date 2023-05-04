import asyncio
import os
import aiohttp
from zeep import AsyncClient, Client, Settings
from zeep.transports import AsyncTransport
from zeep.helpers import serialize_object
from zeep.xsd import SkipValue

from app.api.api_v1.models.systems.fp import PatchXml

WSDL_URL = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"


async def get_auth_headers() -> dict:
    key = os.environ.get("PROVIDERS_STETSON_INITIAL_TEST_KEY")
    login_name = os.environ.get("PROVIDERS_STETSON_INITIAL_TEST_LOGIN_NAME")
    login_password = os.environ.get("PROVIDERS_STETSON_INITIAL_TEST_LOGIN_PASSWORD")

    return {
        "AuthHeader": {
            "Key": key,
            "Login": {
                "LoginName": login_name,
                "LoginPassword": login_password,
                "FirstName": SkipValue,
                "LastName": SkipValue,
                "Email": SkipValue,
                "Phone": SkipValue,
                "UserID": SkipValue,
            },
            "SiteID": SkipValue,
            "LogImport": True,
        }
    }


async def get_agreement_request_payload(quote_id: str) -> dict:
    auth_headers = await get_auth_headers()
    return {"quoteID": quote_id, "_soapheaders": auth_headers}


async def get_agreement(quote_id: str) -> str:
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
