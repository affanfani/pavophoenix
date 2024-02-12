from app.utils import db
from psycopg.rows import dict_row

class LineOfBusiness:

    async def get_lines_of_business(application_uid=None):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                if application_uid:
                    await cursor.execute(
                        """
                        SELECT lob.lob_uid, lob.lob_name
                        FROM reference.lob AS lob
                        INNER JOIN funnel.policy AS pol
                            ON lob.lob_uid = pol.lob_uid 
                        WHERE pol.application_uid =  %s
                          AND (pol.is_endorsement IS NULL OR pol.is_endorsement = FALSE)
                          AND (pol.is_cancellation IS NULL OR pol.is_cancellation = FALSE)
                        """
                        , (application_uid,)
                    )
                else:
                    await cursor.execute(
                        """
                        SELECT lob_uid, lob_name
                        FROM reference.lob
                        ORDER BY lob_name ASC
                        """
                    )
                record = await cursor.fetchall()
                return record


