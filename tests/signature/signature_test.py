import json
import os
import requests
import signnow_python_sdk
from datetime import datetime


if __name__ == "__main__":
    # signature_locations_template = [
    #     {
    #         "id": "0d1cdafe52da4486abf4e00763197e4213bb09f1",
    #         "type": "signature",
    #         "role_id": "c1d81c58ac9346dbbd285bcb4f4596e9b37ed072",
    #         "json_attributes": {
    #             "page_number": 0,
    #             "x": 338,
    #             "y": 562,
    #             "width": 120,
    #             "height": 34,
    #             "required": true,
    #             "name": "Signature_1",
    #             "allowed_types": ["type", "draw", "upload"],
    #         },
    #         "role": "Recipient 1",
    #         "originator": "admin@pavoinsure.com",
    #         "fulfiller": null,
    #         "field_request_id": null,
    #         "element_id": null,
    #         "field_request_canceled": null,
    #         "template_field_id": null,
    #         "field_id": null,
    #     },
    #     {
    #         "id": "537d3daccc4642da8cca710f18df9a07d968aede",
    #         "type": "signature",
    #         "role_id": "621e9cc957b847c4b96127598dcfcce7af1ebda9",
    #         "json_attributes": {
    #             "page_number": 0,
    #             "x": 341,
    #             "y": 713,
    #             "width": 120,
    #             "height": 34,
    #             "required": true,
    #             "name": "Signature_2",
    #             "allowed_types": ["type", "draw", "upload"],
    #         },
    #         "role": "Recipient 2",
    #         "originator": "admin@pavoinsure.com",
    #         "fulfiller": null,
    #         "field_request_id": null,
    #         "element_id": null,
    #         "field_request_canceled": null,
    #         "template_field_id": null,
    #         "field_id": null,
    #     },
    # ]

    # Rewrite the above to use os.environ.get() to get the client_id and client_secret
    signnow_python_sdk.Config(
        client_id=os.environ.get("SIGNNOW_CLIENT_ID"),
        client_secret=os.environ.get("SIGNNOW_CLIENT_SECRET"),
        environment="production",
    )

    # Create access_token for the user
    access_token = signnow_python_sdk.OAuth2.request_token(
        os.environ.get("SIGNNOW_USERNAME"),
        os.environ.get("SIGNNOW_PASSWORD"),
        "*",
    )

    # doc_data = signnow_python_sdk.Document.get(
    #     document_id="8343ddb19ea44639b91881ca8ebf731ebba952d4",
    #     access_token=access_token["access_token"],
    # )

    # fields = doc_data.get("fields", [])

    # # Print fields as JSON
    # print(json.dumps(fields, indent=2))

    print(access_token)
    # Create the PUT /document payload
    doc_payload = {
        # Base on template at top, note only following fields required.
        #  "x": 61,
        #         "y": 100,
        #         "width": 120,
        #         "height": 34,
        #         "page_number": 0,
        #         "role": "Signer 1",
        #         "required": True,
        #         "type": "signature",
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

    file_path = "https://secure.financepro.net/financepro/quote/FinanceAgreement.aspx?auto=e+p9QNfPoL0M8RumBNN5dYbVAC7u+nuUtyvGCmTeSp4BeD/z8FbjNT1NsRx8WDzZM+UlYiKT5mAIiylh+dyDaw=="
    file_location = os.path.join(os.path.dirname(__file__), "FinanceAgreement.pdf")

    # Download file from path

    # Start donwload
    with requests.get(file_path, stream=True) as r:
        r.raise_for_status()
        with open(file_location, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

    # Then upload it to SignNow

    # Get the relative file path for the aggreement using the os
    print(access_token["access_token"])
    # Update document template with payload
    put_doc_response = signnow_python_sdk.Document.upload(
        field_extract=True,
        file_path=file_location,
        access_token=access_token["access_token"],
    )
    doc_id = put_doc_response["id"]

    update_doc_fields_response = signnow_python_sdk.Document.update(
        access_token=access_token["access_token"],
        document_id=doc_id,
        data_payload=doc_payload,
    )
    print(update_doc_fields_response)

    # Now send it to signees, first
    # jonahease@gmail.com
    # then
    # ease.spam@gmail.com

    to = [
        {"email": "jonahease@gmail.com", "role_id": "", "role": "Signer 1", "order": 1},
        {"email": "ease.spam@gmail.com", "role_id": "", "role": "Signer 2", "order": 2},
    ]

    invite_payload = {"to": to, "from": "admin@pavoinsure.com"}

    # Create a new invite
    invite_response = signnow_python_sdk.Document.invite(
        access_token=access_token["access_token"],
        document_id=doc_id,
        invite_payload=invite_payload,
    )

    #

    print(invite_response)

    # Kick off the process of a signature.
