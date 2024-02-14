from fastapi import APIRouter, FastAPI, Depends
from .middleware.oauth import OAuthMiddleware

from .endpoints.oauth import token

from .endpoints import (
    heartbeat,
    hello,
    application,
    applications,
    lines_of_business,
    policy,
    quote,
    agreement,
    accept,
    abandon,
    agency,
    send_quotes,
)

oauth_middleware = OAuthMiddleware()
def is_authenticated(authenticated: dict = Depends(oauth_middleware)):
    return authenticated

# Below routes are all protected by OAuth2 Bearer token
# =====================================================
router_secured = APIRouter(dependencies=[Depends(is_authenticated)])
router_secured.include_router(heartbeat.router, prefix="/heartbeat", tags=["Heartbeat"])
router_secured.include_router(hello.router, prefix="/hello", tags=["Greeting"])
router_secured.include_router(application.router, prefix="/application", tags=["Application"])
router_secured.include_router(applications.router, prefix="/applications", tags=["Applications"])
router_secured.include_router(quote.router, prefix="/quote", tags=["Quotes"])
router_secured.include_router(policy.router, prefix="/policy", tags=["Policies"])
router_secured.include_router(agreement.router, prefix="/agreement", tags=["Agreements"])
router_secured.include_router(accept.router, prefix="/accept", tags=["Offer Acceptance"])
router_secured.include_router(abandon.router, prefix="/abandon", tags=["Abandon Offer"])
router_secured.include_router(send_quotes.router, prefix="/send_quotes", tags=["Send Quotes"])
router_secured.include_router(agency.router, prefix="/agency", tags=["Entities"])
router_secured.include_router(lines_of_business.router, prefix="/linesofbusiness", tags=["Lines of Business"])

# Below routes are all publicly accessible without OAuth Bearer token authentication
# ==================================================================================
router_public = APIRouter()
#router_public.include_router(hello.router, prefix="/hello", tags=["Greeting"])

# OAuth2 endpoints
router_public.include_router(token.router, prefix="/oauth/token", tags=["OAuth2 Token"])
