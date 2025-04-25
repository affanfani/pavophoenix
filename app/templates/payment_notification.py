email_body = """
<!DOCTYPE html>
<html lang="en" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:v="urn:schemas-microsoft-com:vml">
<head>
    <title></title>
    <meta content="text/html; charset=utf-8" http-equiv="Content-Type" />
    <meta content="width=device-width, initial-scale=1.0" name="viewport" />
    <style>
        * {{
            box-sizing: border-box;
        }}
        body {{
            margin: 0;
            padding: 0;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            background-color: #ffffff;
        }}
        a[x-apple-data-detectors] {{
            color: inherit !important;
            text-decoration: inherit !important;
        }}
        #MessageViewBody a {{
            color: inherit;
            text-decoration: none;
        }}
        p {{
            line-height: inherit
        }}
        .desktop_hide,
        .desktop_hide table {{
            mso-hide: all;
            display: none;
            max-height: 0px;
            overflow: hidden;
        }}
        .image_block img+div {{
            display: none;
        }}
        @media (max-width:768px) {{
            .mobile_hide {{
                display: none;
            }}
            .row-content {{
                width: 100% !important;
            }}
            .stack .column {{
                width: 100%;
                display: block;
            }}
            .mobile_hide {{
                min-height: 0;
                max-height: 0;
                max-width: 0;
                overflow: hidden;
                font-size: 0px;
            }}
            .desktop_hide,
            .desktop_hide table {{
                display: table !important;
                max-height: none !important;
            }}
            .row-1 .column-1,
            .row-3 .column-1 {{
                padding: 30px 20px !important;
            }}
        }}
    </style>
</head>
<body style="background-color: #ffffff; margin: 0; padding: 0; -webkit-text-size-adjust: none; text-size-adjust: none;">
    <!-- Centering Table -->
    <table border="0" cellpadding="0" cellspacing="0" class="nl-container" role="presentation"
        style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; background-color: #ffffff; width: 100%; height: 100vh; max-width: 795px; margin: 0 auto;"
        width="100%" height="100%">
        <tbody>
            <tr>
                <td align="center">
                    <table align="center" border="0" cellpadding="0" cellspacing="0" class="row row-1"
                        role="presentation" style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; width: 100%">
                        <tbody>
                            <tr>
                                <td>
                                    <table align="center" border="0" cellpadding="0" cellspacing="0"
                                        class="row-content stack" role="presentation"
                                        style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; background-color: #f3f3f3; border-radius: 0; color: #000000; width: 100%; margin: 0 auto;"
                                        width="100%">
                                        <tbody>
                                            <tr>
                                                <td class="column column-1"
                                                    style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; font-weight: 400; text-align: left; padding: 20px; vertical-align: middle;"
                                                    width="100%">
                                                    <table border="0" cellpadding="0" cellspacing="0"
                                                        class="image_block block-1" role="presentation"
                                                        style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; width: 100%;">
                                                        <tr>
                                                            <td class="pad" style="width: 100%; padding: 0px;">
                                                                <div align="center">
                                                                    <div style="max-width: 226.5px;">
                                                                        <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_green_background.png"
                                                                            alt="Pavo Logo"
                                                                            style="display: block; height: auto; border: 0; width: 100%; border-radius: 6px;" />
                                                                    </div>
                                                                </div>
                                                            </td>
                                                        </tr>
                                                    </table>
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                    <table align="center" border="0" cellpadding="0" cellspacing="0" class="row row-2"
                        role="presentation" style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; width: 100%">
                        <tbody>
                            <tr>
                                <td>
                                    <table align="center" border="0" cellpadding="0" cellspacing="0"
                                        class="row-content stack" role="presentation"
                                        style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; background-color: #f3f3f3; color: #000000; width: 100%; margin: 0 auto;">
                                        <tbody>
                                            <tr>
                                                <td class="column column-1"
                                                    style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; font-weight: 400; text-align: left; padding: 10px 20px; vertical-align: top;">
                                                    <table border="0" cellpadding="0" cellspacing="0"
                                                        class="paragraph_block block-1" role="presentation"
                                                        style="mso-table-lspace: 0pt; mso-table-rspace: 0pt; word-break: break-word;"
                                                        width="100%">
                                                        <tr>
                                                            <td class="pad"
                                                                style="padding-bottom:5px;padding-left:20px;padding-right:10px;padding-top:10px;">
                                                                <div
                                                                    style="color:#101112;font-family:Arial, Helvetica, sans-serif;font-size:16px;line-height:120%; text-align:left;">
                                                                    <p style="margin: 0; margin-bottom: 20px;">Dear
                                                                        {agent_name},</p>
                                                                    <p style="margin: 0; margin-bottom: 20px;">We are
                                                                        pleased to inform you that a payment has been
                                                                        processed for the following application:</p>
                                                                </div>
                                                            </td>
                                                        </tr>
                                                    </table>
                                                    <table
                                                        style="border-collapse: collapse; width: 100%; margin: 20px 0;">
                                                        <thead>
                                                            <tr>
                                                                
                                                            </tr>
                                                        </thead>
                                                        <tbody>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Insured Name</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    {insured_name}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Agent email</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    {agent_email}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">{quote_field}</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">{quote_value}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Payment Date</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    {payment_date}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Payment Method</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    {payment_method}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Payment Amount</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    ${payment_amount}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">Fees
                                                                </td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    ${fees}</td>
                                                            </tr>
                                                            <tr>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    Payment Type</td>
                                                                <td style="border: 1px solid #ddd; padding: 8px;">
                                                                    {payment_type}</td>
                                                            </tr>
                                                        </tbody>
                                                    </table>
                                                    <p style="margin: 0; margin-bottom: 20px;">If you have any
                                                        questions, please don't hesitate to reach out to us.</p>
                                                    <p style="margin: 0; margin-bottom: 20px;">Best regards,<br>The Team
                                                    </p>
                                                    <p style="margin-top: 20px; font-size: 12px; color: #666;">If you no
                                                        longer wish to receive these emails, you can <a
                                                            href="{unsubscribe_url}"
                                                            style="color: #0066cc;">unsubscribe</a>.</p>
                                                </td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </td>
                            </tr>
                        </tbody>
                    </table>
                </td>
            </tr>
        </tbody>
    </table>
</body>
</html>
"""