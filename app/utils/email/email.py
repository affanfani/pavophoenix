import base64
import os

from app.api.api_v1.models.quote import QuoteResponseDTO


def get_base64_image(file_name):
    script_dir = os.path.dirname(__file__)  # Get the directory of the current script
    image_path = os.path.join(
        script_dir, "./images", file_name
    )  # Build the path to the image
    with open(image_path, "rb") as file:
        encoded_string = base64.b64encode(file.read()).decode()
        return f"data:image/png;base64,{encoded_string}"


pavo_base64_image = get_base64_image("pavo.png")
Provider_ShortCode_To_Image = {
    "stetson": get_base64_image("stetson.png"),
    "agile": get_base64_image("agile.png"),
}
email_svg = """
<svg width="24px" height="24px" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<path fill-rule="evenodd" clip-rule="evenodd" d="M3.75 5.25L3 6V18L3.75 18.75H20.25L21 18V6L20.25 5.25H3.75ZM4.5 7.6955V17.25H19.5V7.69525L11.9999 14.5136L4.5 7.6955ZM18.3099 6.75H5.68986L11.9999 12.4864L18.3099 6.75Z" fill="#080341"/>
</svg>"""


mock_quotes = [
    {
        "uuid": "12345",
        "downPayment": 100,
        "monthlyPayment": 50,
        "numberOfInstallments": 10,
        "providerShortCode": "stetson",
        "displayPosition": 0,
    },
    {
        "uuid": "67890",
        "downPayment": 200,
        "monthlyPayment": 40,
        "numberOfInstallments": 12,
        "providerShortCode": "agile",
        "displayPosition": 1,
    },
]


def format_dollars(amount):
    return f"${amount:.2f}"


signature_html = f"""
<div style="display: flex; align-items: center;">
  <img src="{pavo_base64_image}" alt="Pavo Logo" style="width: 80px; margin-right: 10px;" />
  <div>
    <p>Thank you,</p>
    <p>Pavo Insurance Solutions</p>
    <hr />
    <div style="display: flex; align-items: center;">
    {email_svg}
    <p style="padding-left:8px"> hello@pavoinsure.com</p>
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
          <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 1rem;">
            <div><img src="{provider_image}" alt="{provider_name}" /></div>
            <div>Down Payment: {format_dollars(quote.quote_terms.due_at_signing)}</div>
          </div>
          <hr />
          <div style="display: flex; flex-direction: column; justify-content: space-between; align-items: center; padding-top: 16px;">
            <div>Monthly Payment: {format_dollars(quote.quote_terms.payment_amount)}</div>
            <div>Number of Installments: {quote.quote_terms.number_of_payments}</div>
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

    for quote in quotes:
        email_content += render_finance_option_card(quote)

    email_content = f"""
        <div style="padding:20px; background-color: #f8f8f8;">
        {intro}
        {email_content}
        {disclaimer}
        {signature_html}
        </div>"""

    return email_content


def generate_mock_email_content():
    return generate_email_content(mock_quotes)


# email_content = generate_email_content(mock_quotes)
# print(email_content)

# with open("signature.html", "w") as file:
#     file.write(email_content)
