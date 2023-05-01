from aws_lambda_powertools import Metrics, Logger, Tracer
from fastapi import FastAPI
from mangum import Mangum
from app.api.api_v1.api import router as api_router
from app.utils import db
from app.utils import params

logging = Logger()
tracer = Tracer()
metrics = Metrics()

app = FastAPI()
logging.info("FastAPI app initialized")


# NOTE using @app.on_event() even though some sources seem to suggest it's deprecated
# lifespan events from FastAPI docs (@asynccontextmanager; see https://fastapi.tiangolo.com/advanced/events/#lifespan) did not work
# see notes at https://github.com/PavoInsuranceSolutions/phoenix/issues/6
@app.on_event("startup")
async def open_pool():
    if db.pool is None:
        params.export_ssm_parameter_env_secrects()
        logging.info("Load env secrets")
        db.pool = db.create_pool()
        logging.info("Re-created non-existent database pool")
    await db.pool.open()
    logging.info("Database pool opened")


@app.on_event("shutdown")
async def close_pool():
    await db.pool.close()
    logging.info("Database pool closed")
    db.pool = None
    logging.info("Database pool destroyed")


app.include_router(api_router, prefix="/api/v1")
logging.info("API router added")

handler = Mangum(app)
logging.info("mangum handler created")
