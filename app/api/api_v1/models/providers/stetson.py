# NOTE all files in this directory should implement Connector
# for FinancePro that also means implementing Data, get_headers, and get_quote_request
from copy import deepcopy
from app.utils import params
from .. import quote
from ..systems import fp


class Data(fp.Data):
    @classmethod
    def from_quote(cls, q: quote.Quote):
        d = {}
        d["quote"] = deepcopy(q)
        d["quote_request"] = get_quote_request(q)
        d["headers"] = get_headers(q)
        return cls(**d)


class Connector(fp.Connector):
    @classmethod
    def from_quote(cls, q: quote.Quote):
        data = Data.from_quote(q)
        return cls.from_data_object(data)


def get_headers(q: quote.Quote) -> fp.AuthHeaderDTO:
    # TODO here implement a translation function from quote.Quote
    # in some cases, for some providers, it depends only on the provider
    # for other cases it depends on the GA as well
    # we pass in the whole quote to make this logic flexible and future-proof
    # we use q.parameters.provider_short_name to help avoid copy-paste errors
    key_prefix = f"{q.parameters.provider_short_name}/{q.ga_short_name}"
    login = params.get_parameters(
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


def get_quote_request(q: quote.Quote) -> fp.QuoteDTO:
    # TODO here implement a translation function from quote.Quote
    return
