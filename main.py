import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from aws_lambda_powertools import Metrics, Logger, Tracer

from app.api.api import router_v1_public
from app.utils import params

from dotenv import load_dotenv

load_dotenv()

# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))
metrics = Metrics()

logger.info("Logger initialized")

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
# lifespan events from FastAPI docs (@asynccontextmanager; see https://fastapi.tiangolo.com/advanced/events/#lifespan) did not wor# see notes at https://github.com/PavoInsuranceSolutions/phoenix/issues/6
@app.on_event("startup")
async def open_pool():
    env = os.environ.get("ENV")
    logger.info(f"ENVIRON == {env}")
    # if False:  # NOTE when fixed use `if env != "LOCAL":`
    if env != "LOCAL":
        # set ENV in your `.env` file to 'LOCAL' to skip the parameter store
        # and simply use your local environment variables
        env_manager = params.ParameterHelper()
        logger.info(f"{env_manager}")
        env_manager.load_env_variables()
        env_manager.update_environment_variables()
    print(f"Database Hostname: {os.environ['DB_HOST']}")
    # await db.DatabaseUtil.create()
    logger.info("Re-created non-existent database pool")
    logger.info("Database pool opened")


@app.on_event("shutdown")
async def close_pool():
    # await db.DatabaseUtil._cleanup()
    logger.info("Database pool closed")
    logger.info("Database pool destroyed")


app.include_router(router_v1_public, prefix="/api/v1")
logger.info("API routers included")

handler = Mangum(app)
logger.info("mangum handler created")
