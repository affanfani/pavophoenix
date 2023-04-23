import os
from typing import Literal, Optional
from typing import List, Optional
from xml.etree.ElementTree import Element, SubElement, tostring
from fastapi import APIRouter, HTTPException
from ksuid import KsuidMs
from pydantic import Field
from zeep.xsd import SkipValue
from app.api.api_v1.db.application import create_new_application
from app.api.api_v1.db.carrier import (
    check_carrier_exists,
    insert_carrier_from_dto_into_db,
)
from app.api.api_v1.db.agency import check_agency_agency_exists
from app.api.api_v1.db.insured import (
    check_insured_in_db,
    save_insured_to_db,
)
from app.api.api_v1.db.intermediary import (
    check_intermediary_in_db,
    save_intermediary_to_db,
)
from app.api.api_v1.db.partner import check_partner_in_db
from app.api.api_v1.db.policy import save_policies_to_db

from app.api.api_v1.models.NewApplication import NewApplication
from app.api.api_v1.models.internal.NewCarrier import CarrierDTO
from app.utils import address
from app.utils.fp import get_quote_request, get_soap_headers
from app.utils.io import PavoBase
from app.utils.models import Contact, PatchApplication, ResponseApplication

router = APIRouter()

# All response here can be the same.


# BENJAMIN all of these are somewhat based on the minimum I know i will get from the sample send-application-request
# THat you defined. This is most apparent in the policy. This is simply because otherwise there are an overwhelming amount of fields attached
# TODO also alias all the things to make casing consisntent. I was moving VERY fast through here so unfortunately some little things like that have been left by the way side to
# Priorities trying to get this thing working for now.
class PolicyRequestDTO(PavoBase):
    carrierSameAsApplication: bool
    # Alias these
    policyNumber: str
    lob: str
    lob_uid: str = "lob_2NhNKTOm140PHTjp7qNCFrj7Sbu"  # BENJAMIN also hard coded this now as one thing missing from flow is saving / loading lOB dynamically as i dont know the business reqs around it
    intermediariesSameAsApplication: bool
    inceptionDate: str
    expirationDate: str
    policyTermUnit: str
    policyTerm: int
    premium: int
    fees: list[dict[str, str]]  # Note we arent even enforcing this too much
    customGuid: str


class InsuredRequestDTO(PavoBase):
    uid: Optional[str]
    name: str
    dba: Optional[str]
    addresses: address.InsuredAddresses
    contact: Contact


class IntermediaryRequestDTO(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    addresses: Optional[address.EntityAddresses]
    contact: Optional[Contact]
    placement: Optional[int] = 1  # numbering starts from the agent


class ApplicationRequestDTO(PavoBase):
    partner: Optional[str]  # we may have some free-floating agencies later
    agency: str
    type: Literal["Commercial", "Personal"]
    insured: InsuredRequestDTO
    carrier: Optional[CarrierDTO]
    intermediaries: Optional[list[IntermediaryRequestDTO]]
    policies: list[PolicyRequestDTO]
    # TODO have hard coded these here as the sample request doesn't quite give us enough to populate this. Please check Benjamin


class InternalApplication(PavoBase):
    partner_uid: Optional[str]  # we may have some free-floating agencies later
    agency_uid: str
    type: Literal["Commercial", "Personal"]
    insured_uid: str
    carrier_uid: Optional[str]
    intermediary_uids: Optional[list[str]]  # list of intermediary uids
    policy_uids: list[str]  # list of policy uids


@router.post("/")
async def post_application(application: ApplicationRequestDTO) -> ResponseApplication:
    application_uid = f"pol_{KsuidMs()}"

    partner_uid = application.partner

    await check_partner_in_db(partner_uid)

    agency_uid = application.agency

    await check_agency_agency_exists(agency_uid)

    type = application.type
    if not type:
        raise HTTPException(
            status_code=400,
            detail="application type must be one of 'Commercial' or 'Personal'",
        )

    insured = application.insured
    if insured.uid:
        check_insured_in_db(insured.uid)
    else:
        insured_uid = save_insured_to_db(insured)
        application.insured.uid = insured_uid

    insured_uid = application.insured.uid

    # insured_for_xml_request = {
    #     # TODO Russell actually says we "should" use searchCodes to identify insureds.
    #     # should we consider using something there? maybe wait till we're matching them uniquely?
    #     "SearchCode": SkipValue,  # application.insured.searchCode,
    #     "Name": application.insured.name,
    #     "Address1": application.insured.addresses.business.address1,
    #     "Address2": application.insured.addresses.business.address2,
    #     "City": application.insured.addresses.business.city,
    #     "State": application.insured.addresses.business.state.value,
    #     "Country": "US",
    #     "Zip": application.insured.addresses.business.zip,
    #     "Phone": application.insured.contact.phone,
    #     "Fax": application.insured.contact.fax,
    #     "Email": application.insured.contact.email,
    #     "YearsInBusiness": SkipValue,
    #     "DBAName": application.insured.dba,
    #     "InsuredExternalGuid": SkipValue,
    #     "UseRiskAddress": SkipValue,
    # }

    get_quote_request(
        application=ApplicationRequestDTO, soap_headers={}, pf_provider="Stetson"
    )

    if application.carrier.uid:
        check_carrier_exists(application.carrier.uid)
    else:
        carrier_uid = insert_carrier_from_dto_into_db(application.carrier)
        application.carrier.uid = carrier_uid

    carrier_uid = application.carrier.uid

    intermediary_uids = []
    # Iterate through each intermediary, if a uid is provided assert that its in db, otherwise save it to db and add the uid to the intermediary object
    for intermediary in application.intermediaries:
        if intermediary.uid:
            check_intermediary_in_db(intermediary.uid)
            intermediary_uids.append(intermediary.uid)
        else:
            intermediary_uid = save_intermediary_to_db(intermediary)
            intermediary.uid = intermediary_uid
            intermediary_uids.append(intermediary_uid)

    # These will ALWAYS come in fresh from the request or so i have been told so safe to always create them
    policy_uids = save_policies_to_db(
        application_uid=application_uid, policies=application.policies
    )

    internal_application = InternalApplication(
        partner_uid=partner_uid,
        agency_uid=agency_uid,
        type=type,
        insured_uid=insured_uid,
        carrier_uid=carrier_uid,
        intermediary_uids=intermediary_uids,
        policy_uids=policy_uids,
    )

    soap_headers = get_soap_headers(
        login=os.environ.get("PARTNER_STETSON_ALT_LOGIN"),
        key=os.environ.get("PARTNER_STETSON_ALT_KEY"),
        password=os.environ.get("PARTNER_STETSON_ALT_PASSWORD"),
    )

    # quote_request = get_quote_request(
    #     application=internal_application,
    #     soap_headers=soap_headers,
    #     pf_provider="Stetson",
    # )
    # fp = FP()
    # # print(fp.get_quote_request_xml(quote_request))
    # response = await fp.get_quote()

    # Save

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

    return {}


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


def build_xml_from_DTOs(application_request: ApplicationRequestDTO) -> str:
    def add_child_element(parent: Element, tag: str, text: str) -> None:
        child = SubElement(parent, tag)
        child.text = text

    root = Element("ApplicationRequest")

    # Application
    application = SubElement(root, "Application")
    add_child_element(
        application, "PartnerUID", application_request.partner or "PLACEHOLDER_UID"
    )
    add_child_element(application, "AgencyUID", application_request.agency)
    add_child_element(application, "Type", application_request.type)

    # Insured
    insured = SubElement(root, "Insured")
    insured_data = dict(application_request.insured)
    insured_data["uid"] = insured_data["uid"] or "PLACEHOLDER_UID"
    for key, value in insured_data.items():
        if value is not None:
            add_child_element(insured, key, str(value))

    # Carrier
    if application_request.carrier:
        carrier = SubElement(root, "Carrier")
        carrier_data = dict(application_request.carrier)
        carrier_data["uid"] = carrier_data["uid"] or "PLACEHOLDER_UID"
        for key, value in carrier_data.items():
            if value is not None:
                add_child_element(carrier, key, str(value))

    # Intermediaries
    if application_request.intermediaries:
        intermediaries = SubElement(root, "Intermediaries")
        for interm in application_request.intermediaries:
            intermediary = SubElement(intermediaries, "Intermediary")
            interm_data = dict(interm)
            interm_data["uid"] = interm_data["uid"] or "PLACEHOLDER_UID"
            for key, value in interm_data.items():
                if value is not None:
                    add_child_element(intermediary, key, str(value))

    # Policies
    policies = SubElement(root, "Policies")
    for policy in application_request.policies:
        policy_element = SubElement(policies, "Policy")
        policy_data = dict(policy)
        policy_data["customGuid"] = policy_data["customGuid"] or "PLACEHOLDER_UID"
        for key, value in policy_data.items():
            if value is not None:
                add_child_element(policy_element, key, str(value))

    return tostring(root, encoding="utf-8", method="xml").decode("utf-8")
