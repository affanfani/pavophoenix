import os
import signnow_python_sdk
from datetime import datetime


if __name__ == "__main__":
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

    print(access_token)
    # Create the PUT /document payload
    doc_payload = {
        "texts": [
            {
                "size": 22,
                "x": 61,
                "y": 72,
                "page_number": 0,
                "font": "Arial",
                "data": "a sample text element",
                "line_height": 9.075,
                "client_timestamp": datetime.now().strftime("%s"),
            }
        ],
        "fields": [
            {
                "x": 61,
                "y": 100,
                "width": 120,
                "height": 34,
                "page_number": 0,
                "role": "Signer 1",
                "required": True,
                "type": "signature",
            },
            {
                "x": 61,
                "y": 160,
                "width": 120,
                "height": 12,
                "page_number": 0,
                "label": "New Label",
                "role": "Signer 1",
                "required": True,
                "type": "text",
            },
            {
                "x": 61,
                "y": 178,
                "width": 41,
                "height": 26,
                "page_number": 0,
                "role": "Signer 2",
                "required": True,
                "type": "initials",
            },
        ],
    }

    # Get the relative file path for the aggreement using the os
    file_path = os.path.join(os.path.dirname(__file__), "FinanceAgreement.pdf")
    print(access_token["access_token"])
    # Update document template with payload
    put_doc_response = signnow_python_sdk.Document.upload(
        field_extract=True,
        file_path=file_path,
        access_token=access_token["access_token"],
    )
    print(put_doc_response)

    # Kick off the process of a signature.
