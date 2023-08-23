import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from app.api.api_v1.api import router as api_router
from app.api.api_v1.middleware.jwt import JWT, decode_jwt
from app.utils import db
from aws_lambda_powertools import Metrics, Logger, Tracer
from app.utils import params

# Set up logger
logger = Logger(level="INFO")
tracer = Tracer()
metrics = Metrics()

app = FastAPI()
logger.info("FastAPI app initialized")

origins = [
    "*",
    "http://localhost:5173",  # Your frontend's origin
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# NOTE using @app.on_event() even though some sources seem to suggest it's deprecated
# lifespan events from FastAPI docs (@asynccontextmanager; see https://fastapi.tiangolo.com/advanced/events/#lifespan) did not work
# see notes at https://github.com/PavoInsuranceSolutions/phoenix/issues/6
@app.on_event("startup")
async def open_pool():
    env = os.environ.get("ENV")
    if env != "LOCAL":
        # set ENV in your `.env` file to 'LOCAL' to skip the parameter store
        # and simply use your local environment variables
        params.ParameterHelper(f"/{env}").set_all_env_parameters()
    # await db.DatabaseUtil.create()
    logger.info("Re-created non-existent database pool")
    logger.info("Database pool opened")


@app.on_event("shutdown")
async def close_pool():
    # await db.DatabaseUtil._cleanup()
    logger.info("Database pool closed")
    logger.info("Database pool destroyed")


app.include_router(api_router, prefix="/api/v1")
logger.info("API router added")

handler = Mangum(app)
logger.info("mangum handler created")
