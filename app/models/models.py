# all models must be imported here so they can be autoloaded by the app
# =====================================================================

from app.models import (
    address,
    agency,
    carrier,
    contact,
    contact_type,
    fee_type,
    insured,
    intermediary,
    line_of_business,
    partner,
    provider,
)

from app.models.oauth import (
    authorization_token,
    scope_level,
)

from app.models.application import (
    application,
    application_fee,
    finance_agreement,
    fincance_agreement_esign_status,
    policy,
    policy_fee,
    policy_intermediary,
    quote,
)

from app.models.logging import (
    partner_requests,
    provider_requests,
)

