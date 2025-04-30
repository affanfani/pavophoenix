new_note_email_body = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>New Note Notification</title>
</head>
<body style="font-family: Arial, sans-serif; font-size: 15px; color: #333333; background-color: #ffffff; padding: 20px;">


  <p>A new note has been entered by <strong>{agent_name}</strong> from <strong>{agency_name}</strong> regarding application <strong>{application_uid}</strong>:</p>

  <p style=" font-style: italic; ">“{note_description}”</p>

  <p>Best Regards,</p>
  <p>PAVO Insurance Solutions.</p>

</body>
</html>
"""