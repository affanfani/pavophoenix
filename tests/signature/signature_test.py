# I am well aware that this is not really a test but for now I'm just letting this code live here.
from pprint import pprint
import os

from dropbox_sign import \
    ApiClient, ApiException, Configuration, apis, models

configuration = Configuration(
    # Configure HTTP basic authorization: api_key
    username="34881f7fd8d6358fc1571740270b23fd828e34108458cb7a44bd2197b95d824a"
    # Only a testing token for my account so a bit of a yolo keeping it in here.

    # or, configure Bearer (JWT) authorization: oauth2
    # access_token="YOUR_ACCESS_TOKEN",
)

with ApiClient(configuration) as api_client:
    signature_request_api = apis.SignatureRequestApi(api_client)

    # signer_1 = models.SubSignatureRequestSigner(
    #     email_address="dayyadbiz@gmail.com.com",
    #     name="Jack",
    #     order=0,
    # )

    signer_2 = models.SubSignatureRequestSigner(
        email_address="jonahease@gmail.com",
        name="Jill",
        order=1,
    )

    signing_options = models.SubSigningOptions(
        draw=True,
        type=True,
        upload=True,
        phone=True,
        default_type="draw",
    )

    field_options = models.SubFieldOptions(
        date_format="DD - MM - YYYY",
    )

    data = models.SignatureRequestSendRequest(
        title="NDA with Acme Co.",
        subject="The NDA we talked about",
        message="Please sign this NDA and then we can discuss more. Let me know if you have any questions.",
        signers=[ signer_2],
        cc_email_addresses=[
            "lawyer1@dropboxsign.com",
            "lawyer2@dropboxsign.com",
        ],
        # files=[open("example_signature_request.pdf", "rb")],
        file_urls=[
            "https://secure.financepro.net/financepro/quote/FinanceAgreement.aspx?auto=e+p9QNfPoL0M8RumBNN5dYbVAC7u+nuUtyvGCmTeSp4BeD/z8FbjNT1NsRx8WDzZM+UlYiKT5mAIiylh+dyDaw=="
        ],
        metadata={
            "custom_id": 1234,
            "custom_text": "NDA #9",
        },
        signing_options=signing_options,
        field_options=field_options,
        test_mode=True,
    )

    try:
        response = signature_request_api.signature_request_send(data)
        pprint(response)
    except ApiException as e:
        print("Exception when calling Dropbox Sign API: %s\n" % e)