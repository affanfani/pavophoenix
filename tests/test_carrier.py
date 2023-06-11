import json
import pytest
import pytest_asyncio
from app.api.api_v1.endpoints.application import get_application
from app.api.api_v1.models.application import Application
from app.api.api_v1.models.carrier import Carrier
from app.api.api_v1.models.quote import Quote

from app.utils.db import DatabaseUtil
from app.utils.signature import (
    configure_signnow_sdk,
    create_access_token,
    get_fields_for_document,
    get_signnow_parameters,
)

VALID_APPLICATION_UID = "app_2PtRayERdOZ9qEMU44niFRat5jH"
VALID_CARRIER_UID = "car_2NhP8pD3AKhJ6ER6bP4LftRtfmB"
VALID_APPLICATION_UIDS = [
    "app_2PtRayERdOZ9qEMU44niFRat5jH",
    # "app_2PtRZ5LQk6WXqJf58sqLcnqhsfr",
    # "app_2PuJjgI6mOWhS6cavs2yCCDVP3M",
    # "app_2PvYpfj9s856tbsSf3HQuegRHF1",
    # "app_2Pvyso7h4IFWDuXfepSGgKKDcjS",
    # "app_2PvYVuyWGk4bWW6KOvfJjVNk35n",
    # "app_2PvZfUz2AwT3nvo7OfQq3HQA2AP",
    # "app_2Pw9sBApCqv2DtK6s7mF07SvNqP",
    # "app_2PwKhdBWZcY9N82Jcp8GW2jSMKx",
    # "app_2PwLVuzR0oWE4LfthduCUviicvn",
    # "app_2Q1efna2KnvVbR2sizzivLqmSwY",
    # "app_2Q1fHnxkeG7lScJfBjmLlQDxxaV",
    # "app_2Q1fY77arw0DRG0j2vtDSbpvMnb",
    # "app_2QEwbjz7yHWCfW2GBrj2BUodhOn",
    # "app_2QEwMA3S3B92R7Mi2nlEk6hI3oI",
    # "app_2QF0JF8SkHy7YWN0un4HOK3TgQw",
]


# A fixture that creates and awaits a DatabaseUtil instance
# Yields and then makes sure to call the cleanup method
# @pytest_asyncio.fixture
# async def database_util():
#     database_util = await DatabaseUtil.create()
#     yield database_util
#     await database_util._cleanup()


# Get fields for given document id
@pytest.mark.asyncio
async def test_get_fields_for_document_id():
    document_id = "15d607c46f084477b9290c7126833edf0a55d33c"
    parameters = await get_signnow_parameters()
    configure_signnow_sdk(parameters=parameters)
    access_token = create_access_token(parameters=parameters)
    test_get_fields_for_document_id = get_fields_for_document(
        document_id, access_token=access_token
    )
    print(test_get_fields_for_document_id.get("fields"))


# Expect to catch an error when retrieving the carrier by UID
@pytest.mark.asyncio
async def test_get_carrier_by_invalid_uid():
    with pytest.raises(Exception):
        carrier = await Carrier.from_uid("invalid_uid")


@pytest.mark.asyncio
async def test_get_carrier_by_valid_uid():
    carrier = await Carrier.from_uid(VALID_CARRIER_UID)
    assert carrier.uid == VALID_CARRIER_UID
    # assert carrier.name == "carrier_1"
    # assert carrier.parent is None
    # assert carrier.level == "Carrier"
    # assert carrier.new is False
    # assert carrier.synced_with_db is True


@pytest.mark.asyncio
async def test_get_application_by_uid():
    application = await Application.from_uid(VALID_APPLICATION_UID)


@pytest.mark.asyncio
async def test_get_application_with_ordered_quotes():
    # We are obligated to always return capital as the first quote. For now
    # Just print the quotes out though.
    returnedApplicationDTO = await get_application(VALID_APPLICATION_UID)
    # Map the quotes to a list of just their proivder names
    quotes = list(map(lambda quote: quote.provider, returnedApplicationDTO.quotes))
    print(quotes)
    assert quotes[0] == "Capital Premium Financing"


# Do the above but with many applications to make sure its not a fluke
@pytest.mark.asyncio
async def test_get_application_with_ordered_quotes_many():
    for application_uid in VALID_APPLICATION_UIDS:
        returnedApplicationDTO = await get_application(application_uid)
        # Map the quotes to a list of just their proivder names
        quotes = list(map(lambda quote: quote.provider, returnedApplicationDTO.quotes))
        print(quotes)
        assert quotes[0] == "Capital Premium Financing"
