finance_option_card = """
<tr>
  <td style="width: 50%; text-align: left;padding: 20px 5px;">
    <img src="{provider_image}" alt="{provider_name}" style="max-width: 100px; max-height: 50px; object-fit: contain;" />
  </td>
  <td style="text-align: left;padding: 20px 5px;">
    Down Payment: <span style="font-weight: bold;">{due_at_signing}</span><br />
    Monthly Payments: <span style="font-weight: bold;">{payment_amount}</span><br />
    Installments: <span style="font-weight: bold;">{number_of_payments}</span>
  </td>
</tr>
"""

body_data = """
<html>

  <head>
    <meta />
    <meta content="width=device-width, initial-scale=1.0" />
    <style>
      body {{
        font-family: Arial, sans-serif;
        margin: 0;
        padding: 0;
      }}

      .container {{
        width: 600px;
        margin: 0 auto;
        background-color: #FFFFFF;
        padding: 20px;
      }}

      .header {{
        text-align: left;
        padding-left: 10px;
      }}

      .logo {{
        text-align: center;
      }}

      .logo img {{
        width: 200px;
        height: auto;
        object-fit: contain;
      }}

      table {{
        width: 100%;
        border-collapse: collapse;
        background-color: #F4F4F4;
      }}

      table,
      th,
      td {{
        border: none;     
      }}

      tr {{
        border: 1px solid #ccc;
      }}

      th {{
        text-align: center;
        font-weight: bold;
        background-color: #EDEDED;
      }}

      .details {{
        margin-top: 30px;
        padding-left: 10px;
      }}

      .disclaimer {{
        font-size: 12px;
        margin-top: 10px;
        text-align: left;
      }}

      .footer {{
        text-align: center;
        font-size: 12px;
        color: #666;
      }}
    </style>
    <title>Premium Finance Options</title>
  </head>


  <div class="container">
      <div class="header">
        <p>Hi <span style="font-weight: bold;">{insured_name}</span>,</p>
        <p>Check out these Premium Finance options from <span style="font-weight: bold;">{broker_email}</span> at:</p>
      </div><br />

      <div class="logo">
      <img src="{agency_logo}" alt="{agency_name}" />
    </div><br />

    <p style="margin-left: 10px">Review the details below and contact your broker for more information.</p> 

    <div>
      <table>
        {email_content}
      </table>
    </div>

    <div class="details">
      <p>To secure your preferred premium finance terms, please contact your insurance agent at <span style="font-weight: bold;">{broker_email}</span></p>
    </div><br />

    <div class="footer">
      <p>All quotes subject to approval by finance company.</p>
      <p>PAVO Insurance Solutions Inc. {year}</p>
    </div>
  </div>


</html>
"""