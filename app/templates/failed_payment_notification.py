failure_email_template = """
<div style="background-color: white; padding: 40px 0;">
  <div style="max-width: 600px; margin: auto; background-color: f5f5f5; padding: 30px; font-family: Arial, sans-serif; color: #333;">
    
    <div align="center" style="margin-bottom: 20px;">
      <div style="max-width: 300px;">
        <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_green_background.png"
             alt="Pavo Logo"
             style="display: block; height: auto; border: 0; width: 80%; border-radius: 6px;" />
      </div>
    </div>

    <p>Dear Broker,</p>

    <p>We wanted to inform you that there was an issue processing a payment related to a premium finance application.</p>

    <h3 style="color: #1a1a1a;">Details of the Issue:</h3>
    <ul>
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
    <a href="mailto:hello@pavoinsure.com" style="color: #2e8b57; font-weight: bold;">hello@pavoinsure.com</a>.</p>

    <p>Sincerely,<br />
    Pavo Insure Team</p>

  </div>
</div>
"""