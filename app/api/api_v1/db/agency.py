import os

from fastapi import HTTPException
from psycopg.rows import dict_row
from aws_lambda_powertools import Metrics, Tracer

from ..models import address, agency
from app.utils import db, logging

# Set up logger
logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))
metrics = Metrics()


def get_agency_for_xml_from_db(agency_uid: str) -> agency.AgencyForXML:
    """
    From an agency UID, pull the DB data for that agency.
    And then from the DB data, create an agency object for XML requests to FinancePro.
    """
    try:
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                agency_record = cursor.execute(
                    """
                        SELECT * FROM reference.agency
                        WHERE agency_uid = %s;
                    """,
                    (agency_uid,),
                ).fetchone()
                if not agency_record:
                    raise HTTPException(
                        status_code=404, detail=f"Agency '{agency_uid}' not found"
                    )
                for field in ["uid", "name"]:
                    agency_record[field] = agency_record.pop(f"agency_{field}")
                agency_record["addresses"] = address.EntityAddresses(
                    **agency_record["addresses"]
                )
                return agency.AgencyForXML(**agency_record)
    except Exception as e:
        logger.error(f"An error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


def check_agency_agency_exists(agency_uid: str) -> bool:
    """Check if an agency with a given ID exists."""
    try:
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                existing_record = cursor.execute(
                    """
                        SELECT * FROM reference.agency
                        WHERE agency_uid = %s;
                    """,
                    (agency_uid,),
                ).fetchone()
                return existing_record is not None
    except Exception as e:
        logger.error(f"An error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")
