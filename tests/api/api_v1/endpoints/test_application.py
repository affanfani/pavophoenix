import copy
import os
from psycopg_pool import ConnectionPool
import pytest

from fastapi.testclient import TestClient
from app.api.api_v1.models.NewApplication import NewApplication

from app.main import app
from app.utils import address, db
from app.api.api_v1.db.NewApplication import create_new_application
from app.utils.models import NewPolicy, ReachableContact, RequestCarrier, RequestInsured

client = TestClient(app)

# NewApplication
# partner: Optional[str]
# agency: str
# type: Literal["Commercial", "Personal"]
# insured: RequestInsured
# carrier: Optional[RequestCarrier]
# intermediaries: Optional[List[RequestIntermediary]]
# policies: List[NewPolicy]

# RequestInsured
# uid: Optional[str]
#     name: Optional[str]
#     dba: Optional[str]
#     addresses: Optional[address.InsuredAddresses]
#     contact: Optional[ReachableContact]

# class RequestCarrier(PavoBase):
#     """If UID is not supplied, name is required along with either NAIC code or address."""

#     uid: Optional[str]
#     name: Optional[str]
#     naicCode: Optional[str]
#     address: Optional[address.Address]
# "car_2NhP8pD3AKhJ6ER6bP4LftRtfmB"	"Hartford Underwriters Insurance Company"	"19682"	"{""zip"": ""06155"", ""city"": ""Hartford"", ""state"": ""CT"", ""address1"": ""One Hartford Plaza"", ""canonical"": ""1 hartford plaza hartford connecticut""}"


@pytest.fixture(scope="module", autouse=True)
def test_application_data():
    with client:
        application_data = NewApplication(
            partner=None,
            agency="agcy_2NhOgtYsmWvdiFXTeJzhb6SZKdO",
            type="Commercial",
            # TODO eventually use a real insured here. Can make up all fields
            insured=RequestInsured(
                uid="insd_2Odd5qDV38bzBJMwGdpHjswUm0Z",
                name="Test Insured",
                dba="Test DBA",
                addresses=address.InsuredAddresses(
                    riskMatchesBusinessAddress=True,
                    business=address.Address(
                        address1="123 Test St",
                        city="Test City",
                        state="TX",
                        zip="12345",
                        canonical="123-test-st-test-city-tx-12345",
                    ),
                    mailing=address.Address(
                        address1="123 Test St",
                        city="Test City",
                        state="TX",
                        zip="12345",
                        canonical="123-test-st-test-city-tx-12345",
                    ),
                ),
                contact=ReachableContact(
                    name="Test Contact",
                    phone="223 4563 7890",
                    email="test@test.com",
                ),
            ),
            carrier=RequestCarrier(
                uid="car_2NhP8pD3AKhJ6ER6bP4LftRtfmB",
                name="Hartford Underwriters Insurance Company",
                naicCode="19682",
                address=address.Address(
                    address1="One Hartford Plaza",
                    city="Hartford",
                    state="CT",
                    zip="06155",
                    canonical="1 hartford plaza hartford connecticut",
                ),
            ),
            intermediaries=None,
            policies=[],
            # TODO extend to support policies as well.
            # policies=[NewPolicy(...), NewPolicy(...)],
        )
        yield application_data


def test_post_application(test_application_data):
    test_application_data = copy.deepcopy(test_application_data)
    with client:
        response = client.post(
            "/api/v1/application/", json=test_application_data.dict()
        )
        assert response.status_code == 200
        created_application = NewApplication(**response.json())
        assert created_application.agency == test_application_data.agency
        assert created_application.type == test_application_data.type
        assert created_application.insured == test_application_data.insured
        assert created_application.carrier == test_application_data.carrier
        assert (
            created_application.intermediaries == test_application_data.intermediaries
        )
        assert created_application.policies == test_application_data.policies

        # Test idempotency of the endpoint
        response = client.post(
            "/api/v1/application/", json=test_application_data.dict()
        )
        assert response.status_code == 200
        print("response printed:")
        print(response.json())


# TODO get a nice cleanup working here. Had some troubles passing around the UID as its done in a more functional manner
# @pytest.fixture(scope="module", autouse=True)
# def cleanup(test_application_data):
#     yield
#     with get_pool().connection() as conn:
#         # Clean up test data after tests are complete
#         with db.pool.connection() as conn:
#             with conn.cursor() as cur:
#                 query = """
#                     DELETE FROM funnel.application
#                     WHERE application_uid = %s;
#                 """
#                 cur.execute(query, (test_application_data.uid,))


def get_pool() -> ConnectionPool:
    return ConnectionPool(
        f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
    )
