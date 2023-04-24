from typing import Dict, Optional, List
import json
from typing import Any, Optional
from ksuid import KsuidMs
from app.utils import db
from psycopg.rows import dict_row


def create_application_in_db_required_fields_only(application: any) -> str:
    uid = f"app_{KsuidMs()}"
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into funnel.application (
                      application_uid
                    , application_type
                    , agency_uid
                    
                )
                values (
                      %(uid)s
                    , %(type)s
                    , %(agency)s
                    
                )
                """,
                {
                    "uid": uid,
                    "type": application.type,
                    "agency": application.agency,
                    "insured_uid": application.insured.uid,
                },
            )
    return uid
