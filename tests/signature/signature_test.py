import pytest

from app.utils.signature import (
    SIGNATURE_FIELDS_BY_PROVIDER,
    configure_signnow_sdk,
    create_access_token,
    create_invite_payload,
    get_signnow_parameters,
    prepare_document_payload,
    send_document_invite,
    update_document_fields,
    upload_document_to_signnow,
)


recipient_1_email = "jonahease+test1@gmail.com"
recipient_2_email = "jonahease+test2@gmail.com"

agreement_file_names = [
    "Arizona",
    "California",
    "Florida",
    # "General",
    "Maryland",
    "Missouri",
    "Nevada",
    "NewJersey",
    "NewYork",
    "NorthCarolina",
    "Texas",
]

agreement_file_name_state_code_mapping = {
    "Arizona": "AZ",
    "California": "CA",
    "Florida": "FL",
    "General": "General",
    "Maryland": "MD",
    "Missouri": "MO",
    "Nevada": "NV",
    "NewJersey": "NJ",
    "NewYork": "NY",
    "NorthCarolina": "NC",
    "Texas": "TX",
}


@pytest.mark.asyncio
async def test_get_fields_for_document_id():
    # parameters = await get_signnow_parameters()
    # configure_signnow_sdk(parameters=parameters)
    # access_token = create_access_token(parameters=parameters)
    # signature_fields = SIGNATURE_FIELDS_BY_PROVIDER.get("capital_", None)
    # doc_payload = {"fields": signature_fields}
    # put_doc_response = upload_document_to_signnow(file_path, access_token)
    # doc_id = put_doc_response["id"]
    # update_document_fields(doc_id, doc_payload, access_token)
    # invite_payload = create_invite_payload(recipient_1_email, recipient_2_email)
    # invite_response = send_document_invite(doc_id, invite_payload, access_token)

    # Rewrite the above to be a loop that goes through each file name
    # and uploads it to signnow, using the correct signature fields
    # Loop through each file name
    print("runnign")
    for agreement_file_name in agreement_file_names:
        print("yp")
        # Get the state code for the given file name
        state_code = agreement_file_name_state_code_mapping.get(agreement_file_name)
        # Get the signature fields for the given state code
        # Combine Capital and State signature fields eg capital_CA
        signature_fields = SIGNATURE_FIELDS_BY_PROVIDER.get(
            f"capital_{state_code}", None
        )
        # If we don't have signature fields for the given state code, skip it
        if signature_fields is None:
            print("none")
            continue
        # Get the file path for the given file name
        file_path = f"tests/signature/capitalAgreements/{agreement_file_name}.pdf"
        # Get the signnow parameters
        parameters = await get_signnow_parameters()
        # Configure the signnow sdk
        configure_signnow_sdk(parameters=parameters)
        # Create an access token
        access_token = create_access_token(parameters=parameters)
        # Create a document payload
        doc_payload = {"fields": signature_fields}
        # Upload the document to signnow
        put_doc_response = upload_document_to_signnow(file_path, access_token)
        # Get the document id
        doc_id = put_doc_response["id"]
        # Update the document fields
        update_document_fields(doc_id, doc_payload, access_token)
        # Create an invite payload
        invite_payload = create_invite_payload(recipient_1_email, recipient_2_email)
        # Send the document invite
        invite_response = send_document_invite(doc_id, invite_payload, access_token)
        # Print the invite response
        print(invite_response)
        assert invite_response is not None
