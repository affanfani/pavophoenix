import os
from fastapi import FastAPI, Request, BackgroundTasks
from app.api.api import router_v1_public, router_v1_secured

from app.core.middleware.logging import DBLoggerMiddleware
from fastapi.middleware.cors import CORSMiddleware
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

origins = [
    "*"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger.info("Phoenix API App started")

logger.info("Phoenix API App DB environment variables")
logger.info(f"{os.environ.get('DB_HOST')}")
logger.info(f"{os.environ.get('DB_PORT')}")
logger.info(f"{os.environ.get('DB_USER')}")
logger.info(f"{os.environ.get('DB_PASSWORD')}")
logger.info(f"{os.environ.get('DB_NAME')}")

app.add_middleware(DBLoggerMiddleware)
logger.info("Phoenix API App middleware added")

app.include_router(router_v1_secured, prefix="/api/v1")
app.include_router(router_v1_public, prefix="/api/v1")
logger.info("Phoenix API App routers included")
