import copy
import pytest

from fastapi.testclient import TestClient
from app.main import app
from app.api.api_v1.models.carrier import NewCarrierDTO
from app.utils import address, db

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def test_carrier_data():
    carrier_data = NewCarrierDTO(
        name="Test Carrier",
        naicCode="12345",
        address=address.Address(
            address1="123 Test St",
            city="Test City",
            state="TX",
            zip="12345",
            canonical="123-test-st-test-city-tx-12345",
        ),
    )
    yield carrier_data


@pytest.fixture(scope="module")
def db_pool():
    pool = db.create_pool()
    pool.open()  # Open the pool before using it
    yield pool
    pool.close()  # Close the pool after using it


def test_post_carrier(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 200
        assert response.json()["name"] == test_carrier_data.name
        assert response.json()["naicCode"] == test_carrier_data.naicCode
        assert response.json()["address"] == test_carrier_data.address.dict()

        carrier_uid = response.json()["uid"]

        # Test idempotency of the endpoint
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 200
        assert response.json()["uid"] == carrier_uid
        print(response.json())


# post then get carrier
def test_get_carrier(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 200
        assert response.json()["name"] == test_carrier_data.name
        assert response.json()["naicCode"] == test_carrier_data.naicCode
        assert response.json()["address"] == test_carrier_data.address.dict()

        carrier_uid = response.json()["uid"]
        print("About to look for ID: ", carrier_uid, "")

        response = client.get(f"/api/v1/carrier/{carrier_uid}")
        assert response.status_code == 200
        assert response.json()["name"] == test_carrier_data.name
        assert response.json()["naicCode"] == test_carrier_data.naicCode
        assert response.json()["address"] == test_carrier_data.address.dict()


# Test get without post should error
def test_get_carrier_no_post(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        response = client.get(f"/api/v1/carrier/baduid")
        assert response.status_code == 404


# Test submitting various carriers with incorrect fields should error
def test_post_carrier_invalid_name(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        test_carrier_data.name = ""
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 422


def test_post_carrier_invalid_naic(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        test_carrier_data.naicCode = ""
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 422


def test_post_carrier_invalid_address1(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        test_carrier_data.address.address1 = ""
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 422


# Invalid state should error
def test_post_carrier_invalid_state(test_carrier_data):
    test_carrier_data = copy.deepcopy(test_carrier_data)
    with client:
        test_carrier_data.address.state = "XX"
        response = client.post("/api/v1/carrier/", json=test_carrier_data.dict())
        assert response.status_code == 422


@pytest.fixture(scope="module", autouse=True)
async def cleanup(test_carrier_data, db_pool):  # Add 'async' keyword
    yield

    # Clean up test data after tests are complete
    async with db_pool.connection() as conn:  # Use 'async with' here
        async with conn.cursor() as cur:  # Use 'async with' here too
            query = """
                DELETE FROM reference.carrier
                WHERE carrier_name = %s;
            """
            await cur.execute(
                query, (test_carrier_data.name,)
            )  # Add 'await' before executing the query
