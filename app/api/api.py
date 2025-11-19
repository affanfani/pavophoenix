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
    carrier,
    ledger,
    rpa_job,
    line_of_business,
    rpa_job_api,
    policy, 
    notification,
    application_files,
    s3_uploads,
    provider_agency,
    provider_blacklist
)

from .v1.routes.oauth import token
from app.api.v1.routes.public_files import router as public_files_router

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
router_v1_secured.include_router(carrier.router, prefix="/carrier", tags=["carrier"])
router_v1_secured.include_router(ledger.router, prefix="/ledger", tags=["ledger"])
router_v1_secured.include_router(rpa_job.router, prefix="/rpa", tags=["rpa"])
router_v1_secured.include_router(line_of_business.router, prefix="/lob", tags=["lob"])
router_v1_secured.include_router(policy.router, prefix="/policy", tags=["policy"])
router_v1_secured.include_router(rpa_job_api.router, prefix="/rpa/job", tags=[""])
router_v1_secured.include_router(notification.router, prefix="/notification", tags=["notification"])
router_v1_secured.include_router(application_files.router, prefix="/application-files", tags=["application-files"])
router_v1_secured.include_router(s3_uploads.router, prefix="/s3-uploads", tags=["s3-uploads"])
router_v1_secured.include_router(provider_agency.router, prefix="/provider-agency", tags=["provider-agency"])
router_v1_secured.include_router(provider_blacklist.router, prefix="/provider-blacklist", tags=["provider-blacklist"])

# Below routes are publicly accessible witout OAuth Bearer Token authentication
# =============================================================================
router_v1_public = APIRouter()
router_v1_public.include_router(token.router, prefix="/oauth/token", tags=["oauth2_token"])
router_v1_public.include_router(public_files_router, prefix="/public-files", tags=["public-files"])

