from fastapi import APIRouter, FastAPI, Depends
from .middleware.oauth import OAuthMiddleware

from .endpoints.oauth import token

from .endpoints.webhook import signature

oauth_middleware = OAuthMiddleware()
def is_authenticated(authenticated: dict = Depends(oauth_middleware)):
    return authenticated

# Below routes are all protected by OAuth2 Bearer token
# =====================================================
router_secured = APIRouter(dependencies=[Depends(is_authenticated)])


# Below routes are all publicly accessible without OAuth Bearer token authentication
# ==================================================================================
router_public = APIRouter()
#router_public.include_router(hello.router, prefix="/hello", tags=["Greeting"])

# OAuth2 endpoints
router_public.include_router(signature.router, prefix="/signature-status", tags=["Signature Status"])
