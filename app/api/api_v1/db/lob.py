from psycopg.rows import dict_row
from app.utils import db


def ensure_existing_lob_and_retrieve_uid(lob: str) -> str:
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                "select * from reference.lob where lob_name = %(lob_name)s",
                {"lob_name": lob},
            ).fetchone()
            if not properties:
                raise ValueError(f"{lob} not in list of known LOBs")
            return properties.get("lob_uid")
