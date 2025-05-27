email_carrier_template = """
<!DOCTYPE html>
<html>
<head>
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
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
        max-width: 100%;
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
               class="logo"
               style="width: 80%; max-width: 100%; height: auto; border-radius: 6px; display: block; border: 0;" />
        </div>
      </div>

      <p>Hi Pavo Team,<br /></p>
      <p>A new carrier has been added and is waiting for your approval.</p>
      <p><b>{name}</b></br></p>
      <p>Please review this new carrier through Pavo’s Admin Portal.<br /></p>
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