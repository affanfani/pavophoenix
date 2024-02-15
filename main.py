from fastapi import FastAPI
from app.api.api import router_v1_public

app = FastAPI()

app.include_router(router_v1_public, prefix="/api/v1")