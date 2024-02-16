# all models must be imported here so they can be autoloaded by the app
# =====================================================================

from app.models import (
    address,
    agency,
    carrier,
    contact,
    contact_type,
    insured,
    intermediary,
    line_of_business,
    partner,
    provider,
)

from app.models.OAuth import authorization_token

