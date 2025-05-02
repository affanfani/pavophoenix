# all models must be imported here so they can be autoloaded by the app
# =====================================================================

from app.models import (
    address,
    audit,
    agency,
    carrier,
    contact,
    contact_type,
    insured,
    intermediary,
    line_of_business,
    partner,
)

from app.models.oauth import (
    authorization_token,
    scope_level,
)

from app.models.application import (
    application,
    application_status,
    application_payment,
    fee_type,
    fee,
    application_fee,
    application_payment_fees,
    policy,
    policy_fee,
    policy_intermediary,
    quote,
    endorsement,
    endorsement_policy,
    endorsement_policy_fee,
)

from app.models.logging import (
    partner_requests,
    provider_requests,
)
from app.models.provider import (
    provider,
    provider_agency,
    provider_blacklist,
    provider_carrier,
    provider_intermediary,
    provider_line_of_business,
)