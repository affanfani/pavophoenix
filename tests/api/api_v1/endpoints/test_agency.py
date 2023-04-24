# import copy
# import pytest

# from fastapi.testclient import TestClient
# from phoenix.app.api.api_v1.models.internal.NewAgency import NewAgency
# from app.main import app
# from app.utils import address, db
# from app.utils.models import ReachableContact

# client = TestClient(app)

# #  NewAgency
# #  name: str
# #     addresses: address.EntityAddresses
# #     contact: ReachableContact
# #     generalAgency: Optional[str]
# #     _uid: str = PrivateAttr()


# @pytest.fixture(scope="module", autouse=True)
# def test_agency_data():
#     agency_data = NewAgency(
#         name="Test Agency",
#         addresses=address.EntityAddresses(
#             business=address.Address(
#                 address1="123 Test St",
#                 city="Test City",
#                 state="TX",
#                 zip="12345",
#                 canonical="123-test-st-test-city-tx-12345",
#             ),
#             mailing=address.Address(
#                 address1="123 Test St",
#                 city="Test City",
#                 state="TX",
#                 zip="12345",
#                 canonical="123-test-st-test-city-tx-12345",
#             ),
#         ),
#         contact=ReachableContact(
#             name="Test Contact",
#             phone="223 4563 7890",
#             email="test@test.com",
#         ),
#         generalAgency=None,
#     )
#     yield agency_data


# @pytest.fixture(scope="module")
# def db_pool():
#     pool = db.create_pool()
#     pool.open()  # Open the pool before using it
#     yield pools
#     pool.close()  # Close the pool after using it


# def test_post_agency(test_agency_data):
#     test_agency_data = copy.deepcopy(test_agency_data)
#     with client:
#         response = client.post("/api/v1/agency/", json=test_agency_data.dict())
#         assert response.status_code == 200
#         assert response.json()["name"] == test_agency_data.name
#         assert response.json()["addresses"] == test_agency_data.addresses.dict()
#         assert response.json()["contact"] == test_agency_data.contact.dict()

#         # agency_uid = response.json()["uid"]

#         # Test idempotency of the endpoint
#         response = client.post("/api/v1/agency/", json=test_agency_data.dict())
#         assert response.status_code == 200
#         # assert response.json()["uid"] == agency_uid
#         print(response.json())


# @pytest.fixture(scope="module", autouse=True)
# async def cleanup(test_agency_data, db_pool):  # Add 'async' keyword
#     yield

#     # Clean up test data after tests are complete
#     async with db_pool.connection() as conn:  # Use 'async with' here
#         async with conn.cursor() as cur:  # Use 'async with' here too
#             query = """
#                 DELETE FROM reference.agency
#                 WHERE agency_name = %s;
#             """
#             await cur.execute(
#                 query, (test_agency_data.name,)
#             )  # Add 'await' before executing the query
