from fastapi import APIRouter, Depends

from app.core.middleware.oauth import OAuthMiddleware

from .v1.routes import (
    heartbeat,
    agency,
    application,
    partner,
    quote
)

from .v1.routes.oauth import token

oauth_middleware = OAuthMiddleware()
def is_authenticated(authenticated: dict = Depends(oauth_middleware)):
    return authenticated

# Below routes are all protected by OAuth2 Bearer token
# =============================================================================
router_v1_secured = APIRouter()
router_v1_secured.include_router(heartbeat.router, prefix="/heartbeat", tags=["heartbeat"])
router_v1_secured.include_router(agency.router, prefix="/agency", tags=["agency"])
router_v1_secured.include_router(application.router, prefix="/application", tags=["application"])
router_v1_secured.include_router(partner.router, prefix="/partner", tags=["partner"])
router_v1_secured.include_router(quote.router, prefix="/quote", tags=["quote"])

# Below routes are publicly accessible witout OAuth Bearer Token authentication
# =============================================================================
router_v1_public = APIRouter()
router_v1_public.include_router(token.router, prefix="/oauth/token", tags=["oauth2_token"])