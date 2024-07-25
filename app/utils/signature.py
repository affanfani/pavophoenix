import os
import requests
import signnow_python_sdk

from typing import Any

from . import params
from app.utils import logging

from ..api.api_v1.models.finance_agreement import FinanceAgreement

logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))

# TODO MUKESH help us with the os.path.dirname(__file__) bit below for production!


async def send_signing_invites(
    quote_id: str,
    signer1_email: str,
    signer2_email: str,
    pdf_url: str,
    provider_short_code: str,
    state_code: str,
    agency_name: str,
):
    """
    This is the orchestrator that will primarily be used outside of this module. May in the future want
    to expand on the logic as to which pre filled fields we are including. Although we could also base this off the email as per Katies request.
    """
    #parameters = await get_signnow_parameters()
    #configure_signnow_sdk(parameters=parameters)
    #access_token = create_access_token(parameters=parameters)
    #doc_payload = prepare_document_payload(provider_short_code, state_code)
    #logger.info(f"doc payload {doc_payload}")
    #file_path = "/tmp/FinanceAgreement.pdf"
    #if os.path.exists(file_path) and os.path.isfile(file_path):
    #    os.remove(file_path)
    #logger.info(".write pdf")
    #download_file(pdf_url, file_path)
    #put_doc_response = upload_document_to_signnow(file_path, access_token)
    #doc_id = put_doc_response["id"]
    doc_id = 9999999

    from ..api.api_v1.models.application import Application # needs to be loaded here because of circular imports conflict

    application = await Application.get_application_by_quote(quote_id)
    await FinanceAgreement.add_agreement(application["application_uid"], quote_id, doc_id, signer1_email, signer2_email)
    
    #update_document_fields(doc_id, doc_payload, access_token)

    #invite_payload = create_invite_payload(
    #    signer1_email, signer2_email, from_email=signer2_email, agency_name=agency_name
    #)
    #invite_response = send_document_invite(doc_id, invite_payload, access_token)
    #return invite_response

async def cancel_invite(document_id: str):
    parameters = await get_signnow_parameters()
    configure_signnow_sdk(parameters=parameters)
    access_token = create_access_token(parameters=parameters)

    return signnow_python_sdk.Document.cancel_invite(
        access_token["access_token"],
        document_id,
    )

async def get_signnow_parameters() -> dict[str, Any]:
    # TODO LOW PRIORITY: prefer camelCase to PascalCase?
    # TODO MUKESH OOPS: maybe these should start with a slash? how to resolve.
    param_names = ["ClientID", "ClientSecret", "Environment", "Username", "Password"]
    parameters = await params.get_parameters(param_names, prefix="utilities/signnow")
    assert set(param_names) == set(
        parameters
    ), "able to retrieve all signnow parameters"
    return parameters


def configure_signnow_sdk(parameters: dict[str, Any]):
    signnow_python_sdk.Config(
        client_id=parameters["ClientID"],
        client_secret=parameters["ClientSecret"],
        environment="production",
    )


def create_access_token(parameters: dict[str, Any]):
    return signnow_python_sdk.OAuth2.request_token(
        parameters["Username"],
        parameters["Password"],
        "*",
    )


def prepare_document_payload(provider_short_code: str, state_code: str):
    # signature_fields = SIGNATURE_FIELDS_BY_PROVIDER.get(provider_short_code, None)
    # TODO change this after demo
    logger.info(f"Doc shortcode {provider_short_code}")

    # if the provider is capital, first check if it is one of the states with unique placements
    # if its not it is capital_other
    # if it is unique add the state code after.
    placement = provider_short_code

    if provider_short_code == "capital":
        if state_code in CAPITAL_STATES_WITH_UNIQUE_PLACEMENTS:
            placement = f"capital_{state_code}"
        else:
            placement = "capital_other"

    logger.info(f"finalplacement code chosen:{placement}")
    signature_fields = SIGNATURE_FIELDS_BY_PROVIDER.get(placement, None)
    return {"fields": signature_fields}


def download_file(url, save_path):
    with requests.get(url, stream=True) as r:
        r.raise_for_status()
        with open(save_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)


def upload_document_to_signnow(file_path, access_token):
    return signnow_python_sdk.Document.upload(
        field_extract=True,
        file_path=file_path,
        access_token=access_token["access_token"],
    )


def update_document_fields(document_id, data_payload, access_token):
    return signnow_python_sdk.Document.update(
        access_token=access_token["access_token"],
        document_id=document_id,
        data_payload=data_payload,
    )


def create_invite_payload(signer1_email, signer2_email, from_email, agency_name="Pavo Insurance Solutions"):
    return {
        "to": [
            {"email": signer1_email, "role_id": "", "role": "Recipient 1", "order": 1},
            {"email": signer2_email, "role_id": "", "role": "Recipient 2", "order": 2},
        ],
        "from": from_email,
        "subject": "Signature Request from " + agency_name,
    }


def send_document_invite(document_id, invite_payload, access_token):
    return signnow_python_sdk.Document.invite(
        access_token=access_token["access_token"],
        document_id=document_id,
        invite_payload=invite_payload,
    )


def get_fields_for_document(document_id, access_token):
    """
    :param document_id: the document id
    :param access_token: the access token
    :return: a list of fields for the document
    """
    return signnow_python_sdk.Document.get(
        access_token=access_token["access_token"],
        document_id=document_id,
    )


CAPITAL_STATES_WITH_UNIQUE_PLACEMENTS = [
    "AZ",  # Arizona
    "CA",  # California 15d607c46f084477b9290c7126833edf0a55d33c
    "FL",  # Florida ff910345f8654ad18824ac833504fdd94d84ba63
    "MD",  # Maryland
    "MO",  # Missouri f758cd060d2345b4ba12ecd0b644c050ca5e99c8
    "NC",  # North Carolina
    "NJ",  # New Jersey
    "NV",  # Nevada d9903bb0cc204f24ade637573a743d929d38ba5e
    "NY",  # New York
    "TX",  # Texas
]


SIGNATURE_FIELDS_BY_PROVIDER = {
    "capital_CA": [
        {
            "x": 34,
            "y": 592,
            "width": 128,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 45,
            "y": 573,
            "width": 27,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 200,
            "y": 573,
            "width": 27,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 117,
            "y": 573,
            "width": 63,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 34,
            "y": 737,
            "width": 128,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 327,
            "y": 588,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 322,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_FL": [
        {
            "x": 45,
            "y": 567,
            "width": 28,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 200,
            "y": 567,
            "width": 28,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 120,
            "y": 566,
            "width": 62,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 35,
            "y": 586,
            "width": 128,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 35,
            "y": 738,
            "width": 128,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 312,
            "y": 583,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 312,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_MO": [
        {
            "x": 45,
            "y": 568,
            "width": 28,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 117,
            "y": 568,
            "width": 66,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 196,
            "y": 568,
            "width": 28,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 36,
            "y": 738,
            "width": 120,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 316,
            "y": 578,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 320,
            "y": 736,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_NV": [
        {
            "x": 46,
            "y": 567,
            "width": 23,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 200,
            "y": 567,
            "width": 23,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 117,
            "y": 567,
            "width": 62,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 30,
            "y": 587,
            "width": 120,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 30,
            "y": 737,
            "width": 120,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 317,
            "y": 585,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 317,
            "y": 735,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_NJ": [
        {
            "x": 34,
            "y": 586,
            "width": 168,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 45,
            "y": 566,
            "width": 30,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 118,
            "y": 566,
            "width": 59,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 200,
            "y": 566,
            "width": 23,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 34,
            "y": 738,
            "width": 168,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 324,
            "y": 584,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 324,
            "y": 736,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_other": [
        {
            "x": 45,
            "y": 566,
            "width": 24,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 116,
            "y": 566,
            "width": 63,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 197,
            "y": 566,
            "width": 26,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 31,
            "y": 587,
            "width": 168,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 31,
            "y": 738,
            "width": 168,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 317,
            "y": 583,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 317,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_MD": [
        {
            "x": 29,
            "y": 586,
            "width": 145,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 45,
            "y": 566,
            "width": 31,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 115,
            "y": 566,
            "width": 63,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 198,
            "y": 566,
            "width": 24,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 29,
            "y": 738,
            "width": 145,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 314,
            "y": 584,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 314,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_TX": [
        {
            "x": 43,
            "y": 568,
            "width": 28,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 119,
            "y": 568,
            "width": 61,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 197,
            "y": 568,
            "width": 25,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 29,
            "y": 737,
            "width": 145,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 318,
            "y": 578,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 318,
            "y": 735,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_NY": [
        {
            "x": 43,
            "y": 567,
            "width": 31,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 119,
            "y": 567,
            "width": 64,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 199,
            "y": 567,
            "width": 24,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 32,
            "y": 586,
            "width": 188,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 32,
            "y": 738,
            "width": 188,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 314,
            "y": 582,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 314,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_NC": [
        {
            "x": 28,
            "y": 587,
            "width": 127,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 44,
            "y": 568,
            "width": 32,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 117,
            "y": 568,
            "width": 66,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 199,
            "y": 568,
            "width": 66,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 28,
            "y": 738,
            "width": 127,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 312,
            "y": 583,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 312,
            "y": 734,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital_AZ": [
        {
            "x": 46,
            "y": 568,
            "width": 26,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 120,
            "y": 568,
            "width": 43,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 198,
            "y": 568,
            "width": 25,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 31,
            "y": 584,
            "width": 124,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 27,
            "y": 738,
            "width": 127,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_6",
        },
        {
            "x": 314,
            "y": 584,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 314,
            "y": 736,
            "width": 126,
            "height": 16,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "stetson": [
        {
            "x": 41,
            "y": 564,
            "width": 34,
            "height": 13,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 114,
            "y": 565,
            "width": 63,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 197,
            "y": 565,
            "width": 34,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 33,
            "y": 584,
            "width": 220,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 27,
            "y": 734,
            "width": 220,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 311,
            "y": 575,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 311,
            "y": 733,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "agile": [
        {
            "x": 32,
            "y": 699,
            "width": 129,
            "height": 14,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 173,
            "y": 699,
            "width": 129,
            "height": 14,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 316,
            "y": 699,
            "width": 129,
            "height": 14,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 460,
            "y": 699,
            "width": 129,
            "height": 14,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 32,
            "y": 668,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 316,
            "y": 668,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
    "capital": [
        {
            "x": 28,
            "y": 584,
            "width": 220,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
            "allowed_types": [],
        },
        {
            "x": 42,
            "y": 566,
            "width": 34,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
            "allowed_types": [],
        },
        {
            "x": 116,
            "y": 563,
            "width": 68,
            "height": 14,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_4",
            "allowed_types": [],
        },
        {
            "x": 198,
            "y": 566,
            "width": 34,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_5",
            "allowed_types": [],
        },
        {
            "x": 28,
            "y": 737,
            "width": 220,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_2",
            "allowed_types": [],
        },
        {
            "x": 312,
            "y": 580,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "signature",
            "name": "Signature_1",
            "allowed_types": ["type", "draw", "upload"],
        },
        {
            "x": 312,
            "y": 734,
            "width": 173,
            "height": 15,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
}
