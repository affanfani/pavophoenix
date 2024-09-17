finance_option_card = """
<div style="background-color: white; padding: 1rem; border-radius: 6px; box-shadow: 0px 1px 2px 0px rgba(27, 36, 44, 0.12); margin-bottom: 24px;">
    <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-bottom: 1rem;">
    <tr>
    <td><img src="{provider_image}" alt="{provider_name}" style="width: 134px;" /></td>
    <td align="right">Down Payment: {due_at_signing}</td>
    </tr>
    </table>
    <hr />
    <div style="display: flex; flex-direction: column; justify-content: space-between; align-items: center; padding-top: 16px;">
    <table width="100%" border="0" cellspacing="0" cellpadding="0" style="margin-bottom: 1rem;">
    <tr>
    <td>Monthly Payment: {payment_amount}</td>
    <td align="right">Number of Installments: {number_of_payments}</td>
    </tr>
    </table>
    </div>
</div>
"""

body_data = """
<div style="padding:20px; background-color: #f8f8f8; max-width: 500px;">
<p>Hi,</p>
<p>Your insurance broker has sent you premium finance options to consider. Please review below and contact your broker.</p>
{email_content}
<p>All quotes subject to review<p/>
<div style="display: flex; align-items: center;">
  <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_drop_shadow.png" alt="Pavo Logo" style="width: 80px; margin-right: 10px;" />
  <div>
    <p>Thank you,</p>
    <p>Pavo Insurance Solutions</p>
    <hr />
    <div style="display: flex; align-items: center;">
    <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/mail2x.png" alt="Email Icon"  style="width:20px; height:16px; margin-right: 10px; align-self: center;" />
    <p style="margin: 0; align-self: center;"> hello@pavoinsure.com</p>
    </div>
  </div>
</div>
</div>
"""

body_data_agent = """
<div style="padding:20px; background-color: #f8f8f8; max-width: 500px;">
<p>Hi,</p>
<p>Please select the premium finance option for your insured, {insured_name}, or mail him to choose the option {insured_email} </p>
{email_content}
<p>All quotes subject to review<p/>
<div style="display: flex; align-items: center;">
  <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_drop_shadow.png" alt="Pavo Logo" style="width: 80px; margin-right: 10px;" />
  <div>
    <p>Thank you,</p>
    <p>Pavo Insurance Solutions</p>
    <hr />
    <div style="display: flex; align-items: center;">
    <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/mail2x.png" alt="Email Icon"  style="width:20px; height:16px; margin-right: 10px; align-self: center;" />
    <p style="margin: 0; align-self: center;"> hello@pavoinsure.com</p>
    </div>
  </div>
</div>
</div>
"""