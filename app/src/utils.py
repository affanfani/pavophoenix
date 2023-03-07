import logging
import os

from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.metrics import MetricUnit, Metrics
from aws_lambda_powertools.utilities.typing import LambdaContext

log_level = os.getenv("LOG_LEVEL", "INFO")
logger = Logger(service="my-service", level=log_level)
tracer = Tracer(service="my-service")
metrics = Metrics()

class CustomException(Exception):
    pass

def custom_handler(event, context):
    try:
        logger.info("Event received")
        tracer.put_metadata(key="event", value=event)

        raise CustomException("An error occurred")

    except CustomException as e:
        metrics.add_metric(name="errors", unit=MetricUnit.Count, value=1)
        logger.exception("Error handling event")
        raise e
