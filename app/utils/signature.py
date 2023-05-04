import json
import os
import requests
import signnow_python_sdk
from datetime import datetime


def configure_signnow_sdk():
    signnow_python_sdk.Config(
        client_id=os.environ.get("SIGNNOW_CLIENT_ID"),
        client_secret=os.environ.get("SIGNNOW_CLIENT_SECRET"),
        environment="production",
    )


def create_access_token():
    return signnow_python_sdk.OAuth2.request_token(
        os.environ.get("SIGNNOW_USERNAME"),
        os.environ.get("SIGNNOW_PASSWORD"),
        "*",
    )


def prepare_document_payload():
    return {
        "fields": [
            {
                "x": 338,
                "y": 562,
                "width": 120,
                "height": 34,
                "page_number": 0,
                "role": "Signer 1",
                "required": True,
                "type": "signature",
                "name": "Signature_1",
                "allowed_types": ["type", "draw", "upload"],
            },
            {
                "x": 341,
                "y": 713,
                "width": 120,
                "height": 34,
                "page_number": 0,
                "role": "Signer 2",
                "required": True,
                "type": "signature",
                "name": "Signature_2",
                "allowed_types": ["type", "draw", "upload"],
            },
        ],
    }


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
            {"email": signer1_email, "role_id": "", "role": "Signer 1", "order": 1},
            {"email": signer2_email, "role_id": "", "role": "Signer 2", "order": 2},
        ],
        "from": "admin@pavoinsure.com",
    }


def send_document_invite(document_id, invite_payload, access_token):
    return signnow_python_sdk.Document.invite(
        access_token=access_token["access_token"],
        document_id=document_id,
        invite_payload=invite_payload,
    )


def send_signing_invites(signer1_email, signer2_email, pdf_url):
    """
    This is the orchestrator that will primarily be used outside of this module. May in the future want
    to expand on the logic as to which pre filled fields we are including. Although we could also base this off the email as per Katies request.
    """

    # TODO Jonah make the email of the broker pick a pre filled field of text to insert into the pdf.
    configure_signnow_sdk()

    access_token = create_access_token()

    doc_payload = prepare_document_payload()

    file_path = os.path.join(os.path.dirname(__file__), "FinanceAgreement.pdf")

    download_file(pdf_url, file_path)

    put_doc_response = upload_document_to_signnow(file_path, access_token)
    doc_id = put_doc_response["id"]

    update_doc_fields_response = update_document_fields(
        doc_id, doc_payload, access_token
    )

    invite_payload = create_invite_payload(signer1_email, signer2_email)

    invite_response = send_document_invite(doc_id, invite_payload, access_token)

    return invite_response
