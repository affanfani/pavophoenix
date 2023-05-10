import copy, os, json, asyncio
from pathlib import Path
from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg_pool import ConnectionPool
import pytest

from fastapi.testclient import TestClient
from app.api.api_v1.db.agency import get_agency_for_xml_from_db
from app.api.api_v1.db.application import create_application_in_db_required_fields_only
from app.api.api_v1.db.carrier import (
    check_carrier_exists,
    insert_carrier_from_dto_into_db,
)
from app.api.api_v1.db.intermediary import (
    check_intermediary_in_db,
    save_intermediary_to_db,
)
from app.api.api_v1.db.policy import save_policies_to_db
from app.api.api_v1.endpoints.application import (
    ApplicationRequestDTO,
)

from app.main import app
from app.utils import db, params
from app.utils.fp import FP, get_quote_request, get_soap_headers

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def test_application_data():
    here = Path(__file__)
    request_directory = here.parents[1] / "requests"
    request_file = request_directory / f"{here.stem}.json"
    with open(request_file, "r") as f:
        request = json.load(f)
    with client:
        # TODO eventually use a real insured here. Can make up all fields
        # TODO extend to support policies as well.
        # policies=[NewPolicy(...), NewPolicy(...)],
        application_data = ApplicationRequestDTO(**request)
        yield application_data


@pytest.mark.asyncio
async def test_get_quote_request(test_application_data):
    test_application_data = copy.deepcopy(test_application_data)

    if test_application_data.carrier.uid:
        check_carrier_exists(test_application_data.carrier.uid)
    else:
        carrier_uid = insert_carrier_from_dto_into_db(test_application_data.carrier)
        test_application_data.carrier.uid = carrier_uid

    carrier_uid = test_application_data.carrier.uid

    intermediary_uids = []
    # Iterate through each intermediary, if a uid is provided assert that its in db, otherwise save it to db and add the uid to the intermediary object
    for intermediary in test_application_data.intermediaries:
        if intermediary.uid:
            check_intermediary_in_db(intermediary.uid)
            intermediary_uids.append(intermediary.uid)
        else:
            intermediary_uid = save_intermediary_to_db(intermediary)
            intermediary.uid = intermediary_uid
            intermediary_uids.append(intermediary_uid)

    app_uid = create_application_in_db_required_fields_only(test_application_data)

    save_policies_to_db(
        application_uid=app_uid, policies=test_application_data.policies
    )
    soap_headers = get_soap_headers(
        login=os.environ.get("PARTNER_STETSON_ALT_LOGIN"),
        key=os.environ.get("PARTNER_STETSON_ALT_KEY"),
        password=os.environ.get("PARTNER_STETSON_ALT_PASSWORD"),
    )
    quote_request = get_quote_request(
        application=test_application_data,
        pf_provider="Stetson",
        soap_headers=soap_headers,
    )
    fp = FP()
    response = await fp.get_quote(quote_request)

    agreement_response = await fp.get_agreement(
        quote_id=response["QuoteID"], soap_headers=soap_headers
    )

    print(agreement_response)


# The goal with this set of tests is to try and get to the point where the output of the get_policy_for_application matches
# The desired output but WITHOUT hardcoding anything in the process.


def get_pool() -> ConnectionPool:
    parameters = ["dbUser", "dbPassword", "dbHost"]
    dbParams = asyncio.run(params.get_parameters(parameters))
    assert set(parameters) == set(
        dbParams
    ), "able to retrieve all database connection parameters"
    return ConnectionPool(
        f"postgresql://{dbParams['dbUser']}:{dbParams['dbPassword']}@{dbParams['dbHost']}:5432"
    )
