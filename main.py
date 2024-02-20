from fastapi import FastAPI
from app.api.api import router_v1_public, router_v1_secured

app = FastAPI()

app.include_router(router_v1_secured, prefix="/api/v1")
app.include_router(router_v1_public, prefix="/api/v1")