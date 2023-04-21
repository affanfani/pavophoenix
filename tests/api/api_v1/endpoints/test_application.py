import copy, os, json
import datetime
from pathlib import Path
from psycopg_pool import ConnectionPool
import pytest

from fastapi.testclient import TestClient
from app.api.api_v1.endpoints.application import (
    NewApplicationRequestDTO,
    NewApplicationResponseDTO,
)

from app.main import app
from app.utils.io import FixJSON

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


class CustomJSONEncoder(FixJSON):
    def default(self, obj):
        if isinstance(obj, datetime.date):
            return obj.isoformat()
        return super(CustomJSONEncoder, self).default(obj)


@pytest.fixture(scope="module", autouse=True)
def test_application_data():
    here = Path(__file__)
    request_directory = here.parents[1] / "requests"
    request_file = request_directory / f"{here.stem}.json"
    with open(request_file, "r") as f:
        request = json.load(f)
        yield request
    # with client:
    #     # TODO eventually use a real insured here. Can make up all fields
    #     # TODO extend to support policies as well.
    #     # policies=[NewPolicy(...), NewPolicy(...)],
    #     application_data = NewApplicationRequestDTO(**request)
    #     yield application_data


def test_post_application(test_application_data):
    test_application_data = copy.deepcopy(test_application_data)

    with client:
        response = client.post(
            "/api/v1/application/",
            json=test_application_data,
        )
        # Printed indented json
        # print(json.dumps(response.json(), indent=4))
        assert response.status_code == 200


def get_pool() -> ConnectionPool:
    return ConnectionPool(
        f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
    )
