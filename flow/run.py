#!/usr/bin/env python

import requests  # pip install requests
import json
from pathlib import Path
from typing import Optional

domain = "https://demo.grus-api.com/"
here = Path(__file__).parent


def main():
    # user sends a Pavo application to get a set of indicative quotes.
    # in the response, 4 fields are defaulted: minimumEarnedPercent, daysToCancel, hasShortRateTerms, and hasFilings.
    # they're underneath the quote in case different providers want to set up different defaults.
    actual = post("application", "01-send-application-request.json")
    expected = read("01-send-application-response.json")
    assert check(actual, expected)

    # user sends a patch to the policy to update it with required information.
    # at launch the info will always be the same
    # but you will notice it at "pleaseVerify" under the quote in the previous application response.
    # this is currently out of sync with the docs; we have it under the application itself
    # it should go under the quote, in case what's required varies in the future from quote to quote.
    actual = patch(
        "policy/pol_2NkhCeOLd5ObU0qjxmEUdH5vEU5",
        "02a-verify-policy-details-request.json",
    )
    expected = read("02a-verify-policy-details-response.json")
    assert check(actual, expected)

    # user refreshes the quote, now that they updated the policy as required
    # we will not request the quote from *our* provider until you send this request
    actual = get("quote/qt_2NmrN3QcwEYdAiYyaIB21rcT4r9")
    expected = read("03-refresh-quote-response.json")
    assert check(actual, expected)

    # similar, but the user actually wants to go back and see *all* the quote options again.
    # when you send this request, we ask our providers for updated versions of any quotes that are stale.
    # at launch, since our providers all ask for the same fields, the quotes will all come back verified!
    actual = get("application/app_2Nkgf7l3rHqmnTXyye0eT5fY4Tc")
    expected = read("04-refresh-all-quotes-response.json")
    assert check(actual, expected)

    # the user wants to see the premium finance agreement PDF.
    # right now there's just one version available, the unsigned one.
    # let's get the URL for it!
    # notice the UID in the URL is just the UID of the quote.
    actual = get("agreement/qt_2NmrN3QcwEYdAiYyaIB21rcT4r9")
    expected = read("05a-get-contract-response.json")
    assert check(actual, expected)

    # the user has paid and Dais has bound the policy!
    # in a moment we'll kick off the signature flow.
    # first, let's add the policy number to the policy.
    # while we don't strictly need to have this on the premium finance agreement,
    # we have it, so why not add it?
    actual = patch(
        "policy/pol_2NkhCeOLd5ObU0qjxmEUdH5vEU5",
        "05b-add-policy-number-request.json",
    )
    expected = read("05b-add-policy-number-response.json")
    assert check(actual, expected)

    # all right it's go-time!
    # notice the UID in the URL is just the UID of the quote.
    # for now there is no request body and no response body!
    # feel free to inform that choice and suggest things that might go here
    actual = post("acceptance/qt_2NmrN3QcwEYdAiYyaIB21rcT4r9")

    # TODO asdf Benjamin come back and fix the payment part of the flow
    # this includes figuring out just sending back 200 instead of a body

    # or, shoot. the insured decided to go a different way.
    # if you can think of a reason to want to mark the whole application as abandoned, that's possible.
    # if nothing else, it would be useful for our metrics, whether or not it's useful or practical on your side.
    actual = patch(
        "application/qt_2NmrN3QcwEYdAiYyaIB21rcT4r9",
        "02b-abandon-application-request.json",
    )
    expected = read("02b-abandon-application-response.json")
    assert check(actual, expected)


def post(endpoint: str, request_file: Optional[str]) -> dict:
    d = {
        "url": domain + endpoint,
        "headers": {"Content-Type": "application/json", "accept": "application/json"},
    }
    if request_file:
        with open(here / request_file, "r") as f:
            d["data"] = f.read()
    response = requests.post(**d)
    return response.json()


def patch(endpoint: str, request_file: str) -> dict:
    url = domain + endpoint
    headers = {"Content-Type": "application/json", "accept": "application/json"}
    with open(here / request_file, "r") as f:
        request = f.read()
    response = requests.patch(url, data=request, headers=headers)
    return response.json()


def get(endpoint: str) -> dict:
    url = domain + endpoint
    headers = {"Content-Type": "application/json"}
    response = requests.get(url, headers=headers)
    return response.json()


def read(response_file: str) -> dict:
    with open(here / response_file, "r") as f:
        response = json.load(f)
    return response


def check(a, b) -> bool:
    if type(a) != type(b):
        return False

    if isinstance(a, dict):
        for k in set([*a.keys(), *b.keys()]):
            if not check(a.get(k, None), b.get(k, None)):
                return False

    if isinstance(a, list):
        if len(a) != len(b):
            return False

        for i in range(len(a)):
            # NOTE requires lists to be in the same order!
            if not check(a[i], b[i]):
                return False

    return True


if __name__ == "__main__":
    main()
