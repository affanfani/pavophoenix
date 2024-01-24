from app.utils import db
from psycopg.rows import dict_row

class Partner:

    async def get_partner(partner_uid):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    SELECT client_secret, allowed_scopes
                    FROM reference.partner
                    WHERE partner_uid = %s
                    """
                    , (partner_uid,)
                )
                record = await cursor.fetchone()
                return record


