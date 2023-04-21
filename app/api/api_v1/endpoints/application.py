from ctypes import addressof
from datetime import date
import decimal
import json
import os
from fastapi import APIRouter, HTTPException
from app.api.api_v1.db.application import create_new_application
from typing import List, Literal, Optional

from pydantic import PrivateAttr
from app.utils.address import Address
from app.utils.fp import FP, get_quote_request, get_soap_headers

from app.utils.io import FixJSON, PavoBase
from app.utils.models import (
    ApplicationLevelFee,
    BaseInsured,
    Contact,
    NewPolicy,
    PolicyLevelFee,
    RequestCarrier,
    RequestInsured,
    RequestIntermediary,
)

from app.api.api_v1.models.application import (
    AddressResponseDTO,
    CarrierResponseDTO,
    GeneralAgencyResponseDTO,
    InsuredResponseDto,
    IntermediaryResponseDTO,
    NewApplication,
    NewApplicationRequestDTO,
    NewApplicationResponseDTO,
    PleaseVerifyResponseDTO,
    PolicyResponseDTO,
    QuoteResponseDTO,
    map_new_application_request_dto_to_application,
)
from app.utils.models import PatchApplication, ResponseApplication

router = APIRouter()


@router.post("/")
async def post_application(
    applicationDto: NewApplicationRequestDTO,
) -> NewApplicationResponseDTO:
    # new_application = create_new_application(application)
    # print("transformed application: ", new_application.json(indent=4))

    # pydantic should have validated things already by this point so can just get to the logic for the most part.
    # if optional fields are present, assert they exist in the db
    # if they don't, return a 400

    if applicationDto.partner:
        # assert_partner_exists(application.partner)
        pass

    if applicationDto.carrier:
        # assert_carrier_exists(application.carrier)
        pass

    provider = "Stetson"
    # Switch statement to use correct provider

    application = map_new_application_request_dto_to_application(applicationDto)
    # How to print the application object in a prettier manner
    print(application)

    soap_headers = get_soap_headers(
        login=os.environ.get("PARTNER_STETSON_ALT_LOGIN"),
        key=os.environ.get("PARTNER_STETSON_ALT_KEY"),
        password=os.environ.get("PARTNER_STETSON_ALT_PASSWORD"),
    )
    quote_request = get_quote_request(
        application=application,
        soap_headers=soap_headers,
        pf_provider="Stetson",
    )
    fp = FP()
    # print(fp.get_quote_request_xml(quote_request))
    response = await fp.get_quote(quote_request)
    print(json.dumps(response, indent=4))
    # Create or find insured

    # Create policies if present (will always be new)

    # Get quotes from providers
    # This is going to be complex.

    # Set aside some "please verify" parts that we know will need to be updated in the policy later.

    # Create application

    # If Id is not set on any of the "Creatable" objects then we will go ahead and create them.

    # Some resources must be created beforehand:
    # Partner - we do this ourselves won't be an endpoint for this.
    # GA, if applicable (has to be created before the agency is created, if the agency is related to one)
    # Agency - we do ourselves for now endpoint just for us but its not actually required for client.
    # Intermediaries - we do ourselves for now endpoint just for us but its not actually required for client.
    # Carrier - we do ourselves for now endpoint just for us but its not actually required for client.

    # Things this endpoint might create (write to db)
    # Insured - sometimes new one created (if not found) or we return with existing one. We do not patch via here.
    # Quotes - depending on if anything come back from the provider
    # Policies - depending on if Dais submits with a policy.
    #   Policies will always be new so we will create them if provided.
    # Application
    # pleaseVerify - please add a little context about this still dont quite have head around it.
    # If we attach please verify it essentially means there is more for the frontend to provide us with in the future ideally via a policy patch providing relevant information
    #

    #  partner: Optional[str]  # we may have some free-floating agencies later
    # agency: str

    # Need a slice of logic in here eventually that determines which quote providers we hit and potentially even how many
    # Different quotes we want from each one.

    # if not new_application.uid:
    #     raise HTTPException(
    #         status_code=500, detail="No UID was set for the application"
    #     )

    return NewApplicationResponseDTO(
        verified=False,
        uid="1234",
        partner_uid="1234",
        agency_uid="1234",
        type="Commercial",
        insured=InsuredResponseDto(
            uid="1234",
            name="John Doe",
            address=AddressResponseDTO(
                uid="1234",
                street="1234",
                city="1234",
                state="TX",
                zip="1234",
            ),
            phone="1234",
            email="1234",
        ),
        carrier=CarrierResponseDTO(
            uid="1234",
            name="1234",
            address=AddressResponseDTO(
                uid="1234",
                street="1234",
                city="1234",
                state="TX",
                zip="1234",
            ),
            phone="1234",
            email="1234",
        ),
        intermediaries=[
            IntermediaryResponseDTO(
                uid="1234",
                name="1234",
                address=AddressResponseDTO(
                    uid="1234",
                    street="1234",
                    city="1234",
                    state="TX",
                    zip="1234",
                ),
                phone="1234",
                email="1234",
            )
        ],
        policies=[
            PolicyResponseDTO(
                uid="1234",
                policy_number="1234",
                effective_date="1234",
                expiration_date="1234",
                policy_type="1234",
                policy_status="1234",
                policy_holder=PolicyHolderResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                insured=InsuredResponseDto(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                carrier=CarrierResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                intermediaries=[
                    IntermediaryResponseDTO(
                        uid="1234",
                        name="1234",
                        address=AddressResponseDTO(
                            uid="1234",
                            street="1234",
                            city="1234",
                            state="TX",
                            zip="1234",
                        ),
                        phone="1234",
                        email="1234",
                    )
                ],
                general_agency=GeneralAgencyResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                please_verify=[
                    PleaseVerifyResponseDTO(
                        uid="1234",
                        type="1234",
                        value="1234",
                    )
                ],
            )
        ],
        quotes=[
            QuoteResponseDTO(
                uid="1234",
                quote_number="1234",
                effective_date="1234",
                expiration_date="1234",
                quote_type="1234",
                quote_status="1234",
                policy_holder=PolicyHolderResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                insured=InsuredResponseDto(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                carrier=CarrierResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                intermediaries=[
                    IntermediaryResponseDTO(
                        uid="1234",
                        name="1234",
                        address=AddressResponseDTO(
                            uid="1234",
                            street="1234",
                            city="1234",
                            state="TX",
                            zip="1234",
                        ),
                        phone="1234",
                        email="1234",
                    )
                ],
                general_agency=GeneralAgencyResponseDTO(
                    uid="1234",
                    name="1234",
                    address=AddressResponseDTO(
                        uid="1234",
                        street="1234",
                        city="1234",
                        state="TX",
                        zip="1234",
                    ),
                    phone="1234",
                    email="1234",
                ),
                please_verify=[
                    PleaseVerifyResponseDTO(
                        uid="1234",
                        type="1234",
                        value="1234",
                    )
                ],
            )
        ],
    )
    # response = ResponseApplication.create_response(new_application)


class PolicyHolderResponseDTO(PavoBase):
    uid: str
    name: str
    address: AddressResponseDTO
    phone: str
    email: str


@router.patch("/{uid}")
async def patch_application(uid: str, application: dict) -> ResponseApplication:
    # Has to effectively go through the process of creating a new application
    # First gets the existing application if found otherwise errors
    # Creates an instance of application from existing data then applies patched data on top of it
    # Prior to applying patched data on top of it need to make sure that each field is valid.
    # Remembering that we don't patch any child objects, we either create or delete them.
    # Example case a patch is submitted but a general agency is changed - what do we do
    # Example case a patch is submitted but only one FIELD is different in the new General agency but with an existing UID is submitted for the General Agency.
    # Please explicitly define what needs to happen with the other relational fields too.

    # workaround, since I accidentally included UID in the class itself
    patch_application = PatchApplication(uid=uid, **application)
    response = ResponseApplication.create_response(patch_application)
    return response


@router.get("/{uid}")
async def get_application(uid: str) -> ResponseApplication:
    # We love this one because its just a lookup - PHEW
    # because of the way I've put all the DB code into the class definitions
    # the easiest way to pull all the application details is with a PatchApplication object
    interim = PatchApplication(uid=uid)
    response = ResponseApplication.create_response(interim)
    return response
