from fastapi import APIRouter, Depends

from app.core.middleware.oauth import OAuthMiddleware

from .v1.routes import (
    heartbeat,
    agency,
    application,
    partner,
    payment,
    provider,
    quote,
    intermediary,
    ledger,
    rpa_job,
    line_of_business,
    rpa_job_api,
    document_processing
)
from .v1 import form_extraction

from .v1.routes.oauth import token

oauth_middleware = OAuthMiddleware()
def is_authenticated(authenticated: dict = Depends(oauth_middleware)):
    return authenticated

# Below routes are all protected by OAuth2 Bearer token
# =============================================================================
router_v1_secured = APIRouter()
router_v1_secured.include_router(heartbeat.router, prefix="/heartbeat", tags=["heartbeat"])
router_v1_secured.include_router(agency.router, prefix="/agencies", tags=["agency"])
router_v1_secured.include_router(application.router, prefix="/applications", tags=["application"])
router_v1_secured.include_router(partner.router, prefix="/partners", tags=["partner"])
router_v1_secured.include_router(payment.router, prefix="/payments", tags=["payments"])
router_v1_secured.include_router(provider.router, prefix="/providers", tags=["provider"])
router_v1_secured.include_router(quote.router, prefix="/quotes", tags=["quote"])
router_v1_secured.include_router(intermediary.router, prefix="/intermediary", tags=["intermediary"])
router_v1_secured.include_router(ledger.router, prefix="/ledger", tags=["ledger"])
router_v1_secured.include_router(rpa_job.router, prefix="/rpa", tags=["rpa"])
router_v1_secured.include_router(line_of_business.router, prefix="/lob", tags=["lob"])
router_v1_secured.include_router(rpa_job_api.router, prefix="/rpa/job", tags=[""])
router_v1_secured.include_router(document_processing.router, prefix="/documents", tags=["document-processing"])
router_v1_secured.include_router(form_extraction.router, prefix="/forms", tags=["form-extraction"])

# Below routes are publicly accessible witout OAuth Bearer Token authentication
# =============================================================================
router_v1_public = APIRouter()
router_v1_public.include_router(token.router, prefix="/oauth/token", tags=["oauth2_token"])

