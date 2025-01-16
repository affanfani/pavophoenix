finance_option_card = """
<tr>
  <td><img src="{provider_image}" alt="{provider_name}"/></td>
  <td>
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
      }}

      .container {{
        width: 600px;
        margin: 0 auto;
      }}

      .header {{
        text-align: left;
        margin-bottom: 20px;
      }}

      .logo {{
        text-align: center;
        margin: 20px 0;
      }}

      .table-container {{
        padding: 20px;
      }}

      table {{
        width: 100%;
        border-collapse: collapse;
        background-color: #F4F4F4;
        /* Light gray background for the table only */
      }}

      table,
      th,
      td {{
        border: 1px solid #ccc;
        padding: 10px;
      }}

      td {{
        text-align: center;
      }}

      .details {{
        text-align: center;
        margin-top: 20px;
      }}

      .disclaimer {{
        font-size: 12px;
        margin-top: 10px;
        text-align: left;
      }}

      .footer {{
        text-align: center;
        margin-top: 30px;
        font-size: 12px;
        color: #666;
      }}
    </style>
    <title>Premium Finance Options</title>
  </head>


  <div class="container">
    <div style="margin: 0 5px;">
      <div class="header">
        <p>Hi <span style="font-weight: bold;">{insured_name}</span>,</p>
        <p>Check out these Premium Finance options from <span style="font-weight: bold;">{broker_email}</span> at:</p>
      </div><br />

      <div class="logo">
        <img src="{agency_logo}" alt="{agency_name}" />
      </div><br /><br />

      <p ">Review the details below and contact your broker for more information.</p>
    </div>

    <div class="table-container">
      <table>
        {email_content}
      </table>
    </div>

    <div class="details">
      <p>To secure your preferred premium finance terms, please contact your insurance agent at <span style="font-weight: bold;">{broker_email}</span></p>
    </div><br />

    <div class="footer">
      <p>All quotes subject to approval by finance company.</p>
      <p>PAVO Insurance Solutions Inc. 2024</p>
    </div>
  </div>


</html>
"""