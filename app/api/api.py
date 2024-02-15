from fastapi import APIRouter

from .v1.routes import heartbeat

# Below routes are publicly accessible witout OAuth Bearer Token authentication
# =============================================================================
router_v1_public = APIRouter()
router_v1_public.include_router(heartbeat.router, prefix="/heartbeat", tags=["heartbeat"])