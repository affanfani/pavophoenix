from fastapi import FastAPI
from mangum import Mangum
from app.api.api_v1.api import router as api_router
from app.utils.db import pool

# NOTE it looks like nothing special needs to be done
# for mangum to handle the DB lifespan events: https://mangum.io/lifespan/

app = FastAPI()


# NOTE using @app.on_event() even though some sources seem to suggest it's deprecated
# lifespan events from FastAPI docs (@asynccontextmanager; see https://fastapi.tiangolo.com/advanced/events/#lifespan) did not work
# see notes at https://github.com/PavoInsuranceSolutions/phoenix/issues/6
# TODO startup and shutdown events haven't been tested in the lambda
# because we haven't connected the lambda to the Postgres DB; see the readme
@app.on_event("startup")
def open_pool():
    print("Running Startup event")
    pool.open()


@app.on_event("shutdown")
def close_pool():
    print("Running shutdown event")
    pool.close()


app.include_router(api_router, prefix="/api/v1")
handler = Mangum(app, lifespan="off")
