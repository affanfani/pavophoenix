# import os, base64
# TODO Jonah this import is tricky b/c it's in the utils directory,
# but it's importing from API v1… which could get us in trouble when we move to v2.
# we can address later.
from app.api.api_v1.models.quote import QuoteResponseDTO, QuoteTermsResponseDTO

image_base_url = "https://dev-phoenix-public-assets-b17479cea1.s3.amazonaws.com/"


# def get_base64_image(file_name):
#     script_dir = os.path.dirname(__file__)  # Get the directory of the current script
#     image_path = os.path.join(
#         script_dir, "./images", file_name
#     )  # Build the path to the image
#     with open(image_path, "rb") as file:
#         encoded_string = base64.b64encode(file.read()).decode()
#         return f"data:image/png;base64,{encoded_string}"


# pavo_base64_image = get_base64_image("pavo.png")
pavo_img_url = image_base_url + "pavo.png"
Provider_ShortCode_To_Image = {
    "stetson": image_base_url + "stetson.png",
    "agile": image_base_url + "agile.png",
    "capital": image_base_url + "capital.png",
}
email_svg_url = image_base_url + "email.png"


mock_quotes: list[QuoteResponseDTO] = [
    QuoteResponseDTO(
        uid="123",
        provider_short_name="stetson",
        quote_terms=QuoteTermsResponseDTO(
            #  fees: Optional[decimal.Decimal] = None
            #     due_at_signing: decimal.Decimal
            #     amount_financed: decimal.Decimal
            #     number_of_payments: int
            #     payment_amount: decimal.Decimal
            #     first_payment_due: date
            due_at_signing=1000.0,
            payment_amount=100.0,
            number_of_payments=10,
            amount_financed=10000.0,
            first_payment_due="2021-10-01",
            effective_apr=10.0,
        ),
    ),
    QuoteResponseDTO(
        uid="456",
        provider_short_name="agile",
        quote_terms=QuoteTermsResponseDTO(
            due_at_signing=2000.0,
            payment_amount=200.0,
            number_of_payments=10,
            amount_financed=20000.0,
            first_payment_due="2021-10-01",
            effective_apr=15.0,
        ),
    ),
]


def format_dollars(amount):
    return f"${amount:,.2f}"


signature_html = f"""
<div style="display: flex; align-items: center;">
  <img src="{pavo_img_url}" alt="Pavo Logo" style="width: 80px; margin-right: 10px;" />
  <div>
    <p>Thank you,</p>
    <p>Pavo Insurance Solutions</p>
    <hr />
    <div style="display: flex; align-items: center;">
    <img src="{email_svg_url}" alt="Email Icon"  style="width:20px; height:16px; margin-right: 10px; align-self: center;" />
    <p style="margin: 0; align-self: center;"> hello@pavoinsure.com</p>
    </div>
  </div>
</div>
"""


def render_finance_option_card(quote: QuoteResponseDTO):
    # TODO get the short code based on the full provider name.
    # Get the provider name from the
    provider_name = quote.provider_short_name
    provider_image = Provider_ShortCode_To_Image[provider_name]

    html = f"""
        <div style="background-color: white; padding: 1rem; border-radius: 6px; box-shadow: 0px 1px 2px 0px rgba(27, 36, 44, 0.12); margin-bottom: 24px;">
          <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-bottom: 1rem;">
            <tr>
            <td><img src="{provider_image}" alt="{provider_name} style="width: 134px;" /></td>
            <td align="right">Down Payment: {format_dollars(quote.quote_terms.due_at_signing)}</td>
            </tr>
            </table>
          <hr />
          <div style="display: flex; flex-direction: column; justify-content: space-between; align-items: center; padding-top: 16px;">
            <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-bottom: 1rem;">
            <tr>
            <td>Monthly Payment: {format_dollars(quote.quote_terms.payment_amount)}</td>
            <td align="right">Number of Installments: {quote.quote_terms.number_of_payments}</td>
            </tr>
            </table>
          </div>
        </div>
      """

    return html


intro = """<p>Hi,</p>
<p>Your insurance broker has sent you premium finance options to consider. Please review below and contact your broker.</p>"""


# Mapping of provider short name based on long name
provider_short_name_to_long_name = {
    "stetson": "Stetson Insurance Funding",
    "agile": "Agile Premium Finance",
    "capital": "Capital Premium Financing",
}

provider_long_name_to_short_name = {
    "Stetson Insurance Funding": "stetson",
    "Agile Premium Finance": "agile",
    "Capital Premium Financing": "capital",
}


def generate_email_content(quotes: QuoteResponseDTO):
    subject = "Premium Finance Quotes from your Broker"
    email_content = ""
    disclaimer = "<p>All quotes subject to review<p/>"

    # Separate the quote with short_name = 'capital'
    capital_quotes = [quote for quote in quotes if quote.provider_short_name == 'capital']

    # Separate the rest of the quotes
    other_quotes = [quote for quote in quotes if quote.provider_short_name != 'capital']

    # Concatenate the capital_quotes at the beginning of the list
    quotelist = capital_quotes + other_quotes

    for quote in quotelist:
        email_content += render_finance_option_card(quote)

    email_content = f"""
        <div style="padding:20px; background-color: #f8f8f8; max-width: 500px;">
        {intro}
        {email_content}
        {disclaimer}
        {signature_html}
        </div>"""

    return email_content

def generate_payment_email_content(quote):
    if quote["quote_parameters"]["provider_short_name"] == "stetson":
        payment_link = "https://uspremiumfinancedownpayment.epaypolicy.com/"
        provider_name = "Stetson Insurance Funding"
        quote_id = quote["external_identifiers"]["QuoteNumber"]
    elif quote["quote_parameters"]["provider_short_name"] == "agile":
        payment_link = "https://agile-pf.epaypolicy.com/"
        provider_name = "Agile Premium Finance"
        quote_id = quote["external_identifiers"]["QuoteNumber"]
    elif quote["quote_parameters"]["provider_short_name"] == "capital":
        payment_link = "https://capitalpremium2.epaypolicy.com/"
        provider_name = "Capital Premium Financing"
        quote_id = quote["external_identifiers"]["QuoteNumber"]
    
    email_content = f"""
        <div style="padding:20px; background-color: #f8f8f8; max-width: 500px;">
        <p>Hi,</p>
        <p>Thank you for choosing PAVO for your premium finance needs. We're delighted to assist you in securing financing for your clients' insurance policies.</p>
        <p>To proceed with initiating the loan, we kindly request your prompt attention in submitting the down payment. Please follow the link below and provide the necessary information:</p>
        <p>{provider_name}: <a href="{payment_link}">{payment_link}</a></p>
        <p>Required Information:</p>
        <ul>
            <li>Quote ID: {quote_id}</li>
            <li>Down Payment: {format_dollars(quote["quote_terms"]["due_at_signing"])}</li>
            <li>First Payment Due: {quote["quote_terms"]["first_payment_due"]}</li>
            <li>Installment Amount: {format_dollars(quote["quote_terms"]["payment_amount"])}</li>
        </ul>
        <p>Please be on the lookout for a digital signature request, which will enable us to lock in the financing terms securely.</p>
        <p>Should you have any inquiries or require assistance throughout the process, please feel free to reach out to us at <a href="mailto:hello@pavoinsure.com">hello@pavoinsure.com</a>.</p>
        <p>Thank you for your business from everyone here at PAVO!</p>
        {signature_html}
        </div>"""

    return email_content


def generate_mock_email_content():
    return generate_email_content(mock_quotes)


# email_content = generate_email_content(mock_quotes)
# print(email_content)

# with open("signature.html", "w") as file:
#     file.write(email_content)
