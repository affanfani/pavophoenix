import logging
from fastapi import FastAPI
from mangum import Mangum
from app.api.api_v1.api import router as api_router
from app.utils import db

# Set up logging
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO
)

app = FastAPI()
logging.info("FastAPI app initialized")


# NOTE using @app.on_event() even though some sources seem to suggest it's deprecated
# lifespan events from FastAPI docs (@asynccontextmanager; see https://fastapi.tiangolo.com/advanced/events/#lifespan) did not work
# see notes at https://github.com/PavoInsuranceSolutions/phoenix/issues/6
@app.on_event("startup")
def open_pool():
    if db.pool is None:
        db.pool = db.create_pool()
        logging.info("Re-created non-existent database pool")
    db.pool.open()
    logging.info("Database pool opened")


@app.on_event("shutdown")
def close_pool():
    db.pool.close()
    logging.info("Database pool closed")
    db.pool = None  # TODO chat with benjamin as to why this is so FUCKED
    logging.info("Database pool destroyed")


app.include_router(api_router, prefix="/api/v1")
logging.info("API router added")

handler = Mangum(app)
logging.info("mangum handler created")
