# NOTE all files in this directory should implement Connector
# for FinancePro that also means implementing Data, get_headers, and get_quote_request
from app.utils import params
from .. import quote
from ..systems import fp


class Data(fp.Data):
    @classmethod
    async def from_quote(cls, q: quote.Quote):
        d = {}
        d["quote"] = q
        d["quote_request"] = fp.QuoteDTO.from_quote(q)
        d["headers"] = await get_headers(q)
        return cls(**d)


class Connector(fp.Connector):
    @classmethod
    async def from_quote(cls, q: quote.Quote):
        data = await Data.from_quote(q)
        return cls.from_data_object(data)


async def get_headers(q: quote.Quote) -> fp.AuthHeaderDTO:
    # TODO here implement a translation function from quote.Quote
    # in some cases, for some providers, it depends only on the provider
    # for other cases it depends on the GA as well
    # we pass in the whole quote to make this logic flexible and future-proof
    # we use q.parameters.provider_short_name to help avoid copy-paste errors
    key_prefix = f"{q.parameters.provider_short_name}/{q.parent.ga_short_name}"
    login = await params.get_parameters(
        key_prefix,
        [
            "FirstName",
            "LastName",
            "Email",
            "Phone",
            "LoginName",
            "LoginPassword",
            "UserID",
        ],
    )
    credentials = params.get_parameters(
        key_prefix,
        ["Key", "SiteID", "LogImport"],
    )
    credentials["Login"] = login
    return fp.AuthHeaderDTO(**credentials)
