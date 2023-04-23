import copy, os, json
from pathlib import Path
from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg_pool import ConnectionPool
import pytest
from psycopg.rows import dict_row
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
    build_xml_from_DTOs,
)
from app.api.api_v1.models.NewApplication import NewApplication
from app.api.api_v1.models.internal.NewAgency import AgencyForXML
from zeep.xsd import SkipValue

from app.main import app
from app.utils import db
from app.utils.fp import FP, get_quote_request, get_soap_headers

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


# # Test if we can load in the application without error
# def test_load_application(test_application_data):
#     test_application_data = copy.deepcopy(test_application_data)
#     assert test_application_data


# # Run the application through the build_xml_from_DTOs and just make sure it doesnt error
# def test_build_xml_from_DTOs(test_application_data):
#     test_application_data = copy.deepcopy(test_application_data)
#     xml = build_xml_from_DTOs(test_application_data)
#     print(xml)
#     assert xml


# # Test get_agency_for_xml_from_db
def test_get_agency_for_xml_from_db(test_application_data):
    test_application_data = copy.deepcopy(test_application_data)
    agencyForXML = get_agency_for_xml_from_db(test_application_data.agency)

    filledAgency = {
        "TerritoryID": SkipValue,
        "Name": agencyForXML.name,
        "SearchCode": SkipValue,  # application.agency.searchCode, ## for now we have no search code for Pavo
        "ContactName": agencyForXML.contact.name,
        "Phone": agencyForXML.contact.phone,
        "Fax": agencyForXML.contact.fax,
        "Email": agencyForXML.contact.email,
        "Address1": agencyForXML.addresses.business.address1,
        "Address2": agencyForXML.addresses.business.address2,
        "City": agencyForXML.addresses.business.city,
        "State": agencyForXML.addresses.business.state.value,
        "Zip": agencyForXML.addresses.business.zip,
        "ExternalCompanyGuid": SkipValue,
        "AddIfNotFound": True,
    }

    # Dump filed agency to json and compare to the expected json
    # print(filledAgency)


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
    # print(quote_request)
    fp = FP()
    # print(fp.get_quote_request_xml(quote_request))
    response = await fp.get_quote(quote_request)

    # print(
    #     fp.get_agreement_request_xml(
    #         quote_id=response["QuoteID"], soap_headers=soap_headers
    #     )
    # )

    agreement_response = await fp.get_agreement(
        quote_id=response["QuoteID"], soap_headers=soap_headers
    )

    print(agreement_response)


# def test_post_application(test_application_data):
#     test_application_data = copy.deepcopy(test_application_data)
#     with client:
#         response = client.post(
#             "/api/v1/application/", json=test_application_data.dict()
#         )
#         assert response.status_code == 200
#         created_application = NewApplication(**response.json())
#         assert created_application.agency == test_application_data.agency
#         assert created_application.type == test_application_data.type
#         assert created_application.insured == test_application_data.insured
#         assert created_application.carrier == test_application_data.carrier
#         assert (
#             created_application.intermediaries == test_application_data.intermediaries
#         )
#         assert created_application.policies == test_application_data.policies

#         # Test idempotency of the endpoint
#         response = client.post(
#             "/api/v1/application/", json=test_application_data.dict()
#         )
#         assert response.status_code == 200
#         print("response printed:")
#         print(response.json())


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
