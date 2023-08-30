from psycopg.rows import dict_row

from app.utils import db


async def ensure_existing_lob_and_retrieve_uid(lob: str) -> str:
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                "select * from reference.lob where lob_name = %(lob_name)s",
                {"lob_name": lob},
            )
            properties = await cursor.fetchone()
            if not properties:
                raise ValueError(f"{lob} not in list of known LOBs")
            return properties.get("lob_uid")
