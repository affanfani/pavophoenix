import logging
from logging.config import dictConfig
from pythonjsonlogger import jsonlogger
import os


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        log_record["levelname"] = record.levelname
        log_record["asctime"] = self.formatTime(record, self.datefmt)
        log_record["name"] = record.name
        log_record["processName"] = record.processName
        log_record["filename"] = record.filename
        log_record["funcName"] = record.funcName
        log_record["lineno"] = record.lineno
        log_record["module"] = record.module
        log_record["threadName"] = record.threadName
        log_record["message"] = record.getMessage()
        log_record["timestamp"] = self.formatTime(record, self.datefmt)

        # Add any additional fields from extra
        if hasattr(record, "extra"):
            for key, value in record.extra.items():
                log_record[key] = value

log_config = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": CustomJsonFormatter,
            "fmt": "%(levelname)s %(message)s %(filename)s %(funcName)s %(lineno)s %(asctime)s %(name)s %(processName)s %(module)s %(threadName)s %(message)s %(timestamp)s",
            "datefmt": "%Y-%m-%dT%H:%M:%SZ%z",
        },
    },
    "handlers": {
        "info_handler": {
            "formatter": "json",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "level": "INFO",
            "filters": ["info_filter"],
        },
        "error_handler": {
            "formatter": "json",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stderr",
            "level": "ERROR",
        },
        "warning_handler": {
            "formatter": "json",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "level": "WARNING",
            "filters": ["warning_filter"],
        },
    },
    "filters": {
        "info_filter": {
            '()': lambda: type('InfoFilter', (), {
                'filter': staticmethod(lambda record: record.levelno == logging.INFO)
            })()
        },
        "warning_filter": {
            '()': lambda: type('WarningFilter', (), {
                'filter': staticmethod(lambda record: record.levelno == logging.WARNING)
            })()
        },
    },
    "loggers": {
        "phoenix": {
            "handlers": ["info_handler", "error_handler", "warning_handler"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

dictConfig(log_config)
logger = logging.getLogger("phoenix")

if os.environ.get("ENV", "local") == "local":
    logger.setLevel(logging.DEBUG)
    for handler in logger.handlers:
        handler.setLevel(logging.DEBUG)

# Ensure all handlers print messages at their intended levels and above
for handler in logger.handlers:
    if handler.level == logging.DEBUG:
        continue  # Already set to DEBUG
    handler.setLevel(min(handler.level, logger.level))

# Add a debug handler when in DEBUG mode to print DEBUG messages to stdout
if logger.level == logging.DEBUG:
    debug_handler = logging.StreamHandler()
    debug_handler.setLevel(logging.DEBUG)
    debug_handler.setFormatter(CustomJsonFormatter(
        fmt=log_config["formatters"]["json"]["fmt"],
        datefmt=log_config["formatters"]["json"]["datefmt"]
    ))
    logger.addHandler(debug_handler)