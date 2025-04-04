failure_email_template = """
<!DOCTYPE html>
<html>
<head>
  <style>
    .email-container {{
      background-color: white;
      padding: 40px 0;
    }}
    
    .email-content {{
      max-width: 600px;
      margin: auto;
      background-color: #F3F3F3;
      padding: 30px;
      font-family: Arial, sans-serif;
      color: #333;
    }}
    
    .logo-container {{
      text-align: center;
      margin-bottom: 20px;
    }}
    
    .logo-wrapper {{
      max-width: 300px;
      margin: auto;
    }}
    
    .logo {{
      display: block;
      height: auto;
      border: 0;
      width: 80%;
      border-radius: 6px;
    }}
    
    .section-heading {{
      color: #1a1a1a;
    }}
    
    .contact-link {{
      color: #006269;
      font-weight: bold;
    }}
    
    .signature-logo {{
      max-width: 113.25px;
    }}
    
    .signature-img {{
      display: block;
      height: auto;
      border: 0;
      width: 100%;
    }}
  </style>
</head>
<body>
  <div class="email-container">
    <div class="email-content">
      
      <div class="logo-container">
        <div class="logo-wrapper">
          <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_green_background.png"
               alt="Pavo Logo"
               class="logo" />
        </div>
      </div>

      <p>Dear {agent_name},</p>

      <p>We wanted to inform you that there was an issue processing the payment for {insured_name} regarding their premium finance application.</p>

      <h3 class="section-heading">Details of the Issue:</h3>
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

      <p>If the payment is not resolved, it may impact the approval or activation of the financing agreement.
      If you have any questions, please contact your insurance agent or 
      <a href="mailto:hello@pavoinsure.com" class="contact-link">hello@pavoinsure.com</a>.</p>

      <p>Sincerely,<br />
      <div class="signature-logo">
        <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_drop_shadow.png" 
             class="signature-img" width="113.25"/>
      </div>

    </div>
  </div>
</body>
</html>
"""