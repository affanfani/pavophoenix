import pytest
import asyncio
from moto import mock_ssm
from app.utils.params import get_parameters
from tests.integration.parameter_store_test import ssm_client


@pytest.fixture
def ssm_client_instance():
    return ssm_client()


@pytest.fixture
def mock_parameter_store():
    return {
        "provider/GA/FirstName": "John",
        "provider/GA/LastName": "Doe",
        "provider/GA/Email": "john.doe@example.com",
    }


@pytest.mark.asyncio
async def test_get_parameters(mock_parameter_store):
    prefix = "provider/GA"
    params = ["FirstName", "LastName", "Email"]

    result = await get_parameters(prefix, params, parameter_store=mock_parameter_store)

    assert result == {
        "provider/GA/FirstName": "John",
        "provider/GA/LastName": "Doe",
        "provider/GA/Email": "john.doe@example.com",
    }


@pytest.mark.asyncio
async def test_get_parameters_partial(mock_parameter_store):
    prefix = "provider/GA"
    params = ["FirstName", "LastName", "Email", "Phone"]

    result = await get_parameters(prefix, params, parameter_store=mock_parameter_store)

    assert result == {
        "provider/GA/FirstName": "John",
        "provider/GA/LastName": "Doe",
        "provider/GA/Email": "john.doe@example.com",
    }


@pytest.mark.asyncio
async def test_get_parameters_no_matching_keys(mock_parameter_store):
    prefix = "provider/GA"
    params = ["NonExistentKey"]

    result = await get_parameters(prefix, params, parameter_store=mock_parameter_store)

    assert result == {}
