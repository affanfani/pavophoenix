import pytest

from fastapi.testclient import TestClient
from app.main import app
from app.api.api_v1.models.NewCarrier import NewCarrier
from app.utils import address, db

client = TestClient(app)


@pytest.fixture(scope="module")
def test_carrier_data():
    return NewCarrier(
        name="Test Carrier",
        naicCode="12345",
        address=address.Address(
            address1="123 Test St",  # Add the 'address1' field
            city="Test City",
            state="TX",  # Update the 'state' field with a valid value
            zip="12345",
            canonical="123-test-st-test-city-tx-12345",  # Update the canonical address with the correct state value
        ),
    )


def test_post_carrier(test_carrier_data):
    response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())

    assert response.status_code == 200
    assert response.json()["name"] == test_carrier_data.name
    assert response.json()["naicCode"] == test_carrier_data.naicCode
    assert response.json()["address"] == test_carrier_data.address.dict()

    carrier_uid = response.json()["uid"]

    # Test idempotency of the endpoint
    response = client.post("/api/v1/carriers/", json=test_carrier_data.dict())
    assert response.status_code == 200
    assert response.json()["uid"] == carrier_uid


@pytest.fixture(scope="module", autouse=True)
def cleanup(test_carrier_data):
    yield

    # Clean up test data after tests are complete
    with db.pool.connection() as conn:
        with conn.cursor() as cur:
            query = """
                DELETE FROM reference.carrier
                WHERE carrier_name = %s;
            """
            cur.execute(query, (test_carrier_data.name,))
