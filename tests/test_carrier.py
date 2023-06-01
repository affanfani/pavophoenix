import pytest
import pytest_asyncio
from app.api.api_v1.models.application import Application
from app.api.api_v1.models.carrier import Carrier

from app.utils.db import DatabaseUtil

VALID_APPLICATION_UID = "app_2PtRayERdOZ9qEMU44niFRat5jH"


# A fixture that creates and awaits a DatabaseUtil instance
# Yields and then makes sure to call the cleanup method
# @pytest_asyncio.fixture
# async def database_util():
#     database_util = await DatabaseUtil.create()
#     yield database_util
#     await database_util._cleanup()


# Expect to catch an error when retrieving the carrier by UID
@pytest.mark.asyncio
async def test_get_carrier_by_invalid_uid():
    with pytest.raises(Exception):
        carrier = await Carrier.from_uid("invalid_uid")


@pytest.mark.asyncio
async def test_get_carrier_by_valid_uid():
    carrier = await Carrier.from_uid("car_2NhP8pD3AKhJ6ER6bP4LftRtfmB")
    assert carrier.uid == "car_2NhP8pD3AKhJ6ER6bP4LftRtfmB"
    # assert carrier.name == "carrier_1"
    # assert carrier.parent is None
    # assert carrier.level == "Carrier"
    # assert carrier.new is False
    # assert carrier.synced_with_db is True


@pytest.mark.asyncio
async def test_get_application_by_uid():
    application = await Application.from_uid(VALID_APPLICATION_UID)
