from fastapi import HTTPException
from psycopg.rows import dict_row

from app.utils import db


# If this clears we just carry on.
async def check_partner_in_db(partner_uid: str):
    if not partner_uid:
        # if there is no partner UID, no need to check
        return

    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            # Only need to check it exists
            partner_record = cur.execute(
                """
                select partner_uid
                from reference.partner
                where partner_uid = %(partner_uid)s;
                """,
                {"partner_uid": partner_uid},
            ).fetchone()

        if not partner_record:
            raise HTTPException(
                status_code=404,
                detail=f"unknown partner '{partner_uid}'",
            )
