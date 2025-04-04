failure_email_template = """
<div style="background-color: white; padding: 40px 0;">
  <div style="max-width: 600px; margin: auto; background-color: #F3F3F3; padding: 30px; font-family: Arial, sans-serif; color: #333;">
    
    <div align="center" style="margin-bottom: 20px;">
      <div style="max-width: 300px;">
        <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_green_background.png"
             alt="Pavo Logo"
             style="display: block; height: auto; border: 0; width: 80%; border-radius: 6px;" />
      </div>
    </div>

    <p>Dear {agent_name},</p>

    <p>We wanted to inform you that there was an issue processing the payment for {insured_name} regarding their premium finance application.</p>

    <h3 style="color: #1a1a1a;">Details of the Issue:</h3>
    <ul>
      <li><strong>Insured:</strong> {insured_name}</li>
      <li><strong>Payment Date:</strong> {payment_date}</li>
      <li><strong>Error:</strong> {error_message}</li>
    </ul>

    <p>To ensure there are no delays in the financing process, please:</p>
    <ol>
      <li>Verify the payment details and available funds.</li>
      <li>Attempt the payment again using the original or an alternative payment method.</li>
      <li>Contact us if further assistance is needed.</li>
    </ol>

    <p>If the payment is not resolved, it may impact the approval or activation of the financing agreement.</p>

    <p>If you have any questions, please contact your insurance agent or 
    <a href="mailto:hello@pavoinsure.com" style="color: #006269; font-weight: bold;">hello@pavoinsure.com</a>.</p>

    <p>Sincerely,<br />
    <div style="max-width: 113.25px;"><img height="auto" src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_drop_shadow.png" style="display: block; height: auto; border: 0; width: 100%;" width="113.25"/></div>

  </div>
</div>
"""
