import os
from fastapi import FastAPI, Request, BackgroundTasks
from app.api.api import router_v1_public, router_v1_secured

from app.core.middleware.logging import DBLoggerMiddleware
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from app.utils.background_tasks import check_quote_accepted
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()
scheduler = BackgroundScheduler()

# Define the cron trigger to run the job at 10:00 AM every day
cron_trigger = CronTrigger(hour=10, minute=0)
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


# The background scheduler setup
scheduler.add_job(check_quote_accepted, cron_trigger)

@app.on_event("startup")
async def startup_event():
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, scheduler.start)

@app.on_event("shutdown")
def shutdown_event():
    scheduler.shutdown()

logger.info("Phoenix API Schedulers Added")