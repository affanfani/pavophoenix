
unsubscribe_template = """
<!DOCTYPE html>
<html lang="en" xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:v="urn:schemas-microsoft-com:vml">

<head>
    <title>Unsubscribed mails</title>
    <meta content="text/html; charset=utf-8" http-equiv="Content-Type" />
    <meta content="width=device-width, initial-scale=1.0" name="viewport" />
    <style>
        * {
                
                box-sizing: border-box;
            }
        

        body {
            
                margin: 0;
                padding: 0;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                background-color: #ffffff;
                font-family: Arial, Helvetica, sans-serif;
            
        }

        table {
                
                border-collapse: collapse;
                width: 100%;
            
        }

        .row-content {
                
                width: 100%;
                max-width: 600px;
                background-color: #f3f3f3;
                border-radius: 10px;
                overflow: hidden;
                text-align: center;
                box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
            
        }

        .content {
                
                padding: 30px 20px;
                color: #101112;
                text-align: center;
            
        }

        .content img {
                
                max-width: 200px;
                height: auto;
                margin-bottom: 20px;
                border-radius: 6px;
            
        }

        .content h1 {
                
                color: #333333;
                font-size: 24px;
                margin-bottom: 10px;
            }
        

        @media (max-width: 768px) {
                
                .content {
                        
                        padding: 20px 15px;
                    }
            
            }
        
    </style>
</head>

<body>
    <table class="row-content" role="presentation">
        <tbody>
            <tr>
                <td>
                    <div class="content">
                        <img src="https://prod-pavo-email-assets-bucket.s3.amazonaws.com/pavo_logo_full_green_background.png"
                            alt="Pavo Logo" />
                        <h1>Unsubscribe Successful</h1>
                        <p style="font-size: 16px; color: #666;">
                            You have been successfully unsubscribed from our notifications. We're sorry to see you go.
                        </p>
                    </div>
                </td>
            </tr>
        </tbody>
    </table>
</body>

</html>

"""