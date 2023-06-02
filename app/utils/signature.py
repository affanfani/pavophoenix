import os
from typing import Any
import requests
import signnow_python_sdk
from . import params

# TODO MUKESH help us with the os.path.dirname(__file__) bit below for production!


async def send_signing_invites(
    signer1_email: str, signer2_email: str, pdf_url: str, provider_short_code: str
):
    """
    This is the orchestrator that will primarily be used outside of this module. May in the future want
    to expand on the logic as to which pre filled fields we are including. Although we could also base this off the email as per Katies request.
    """
    parameters = await get_signnow_parameters()
    configure_signnow_sdk(parameters=parameters)
    access_token = create_access_token(parameters=parameters)
    doc_payload = prepare_document_payload(provider_short_code)
    file_path = "/tmp/FinanceAgreement.pdf"
    if os.path.exists(file_path) and os.path.isfile(file_path):
        os.remove(file_path)
    print(".write pdf")
    download_file(pdf_url, file_path)
    put_doc_response = upload_document_to_signnow(file_path, access_token)
    doc_id = put_doc_response["id"]
    update_document_fields(doc_id, doc_payload, access_token)
    invite_payload = create_invite_payload(signer1_email, signer2_email)
    invite_response = send_document_invite(doc_id, invite_payload, access_token)
    return invite_response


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


def prepare_document_payload(provider_short_code: str):
    # signature_fields = SIGNATURE_FIELDS_BY_PROVIDER.get(provider_short_code, None)
    # TODO change this after demo
    placement = (
        "capital_CA" if provider_short_code == "capital" else provider_short_code
    )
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


def create_invite_payload(signer1_email, signer2_email):
    return {
        "to": [
            {"email": signer1_email, "role_id": "", "role": "Recipient 1", "order": 1},
            {"email": signer2_email, "role_id": "", "role": "Recipient 2", "order": 2},
        ],
        "from": "admin@pavoinsure.com",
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


SIGNATURE_FIELDS_BY_PROVIDER = {
    "capital_CA": [
        {
            "x": 458,
            "y": 541,
            "width": 94,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_1",
        },
        {
            "x": 458,
            "y": 556,
            "width": 94,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_2",
        },
        {
            "x": 458,
            "y": 570,
            "width": 94,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 1",
            "required": True,
            "type": "text",
            "name": "Text_3",
        },
        {
            "x": 223,
            "y": 727,
            "width": 94,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_4",
        },
        {
            "x": 499,
            "y": 705,
            "width": 94,
            "height": 12,
            "page_number": 0,
            "role": "Recipient 2",
            "required": True,
            "type": "text",
            "name": "Text_5",
        },
        {
            "x": 458,
            "y": 523,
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
            "x": 223,
            "y": 705,
            "width": 115,
            "height": 11,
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
            "page_number": 1,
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
            "page_number": 1,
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
            "page_number": 1,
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
            "page_number": 1,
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
            "page_number": 1,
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
            "page_number": 1,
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
            "page_number": 1,
            "role": "Recipient 2",
            "required": True,
            "type": "signature",
            "name": "Signature_2",
            "allowed_types": ["type", "draw", "upload"],
        },
    ],
}
