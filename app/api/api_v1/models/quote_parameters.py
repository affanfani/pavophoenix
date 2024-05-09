from typing import Any, Generator
from psycopg.rows import dict_row
from app.utils import db
from . import base


class QuoteParameters(base.PavoBase):
    provider_name: str
    provider_short_name: str
    provider_uid: str
    # may have more parameters in the future
    # like down payment percentage
    # or number of payments

    def to_record(self) -> str:
        # QuoteParameters are saved to the database as a JSON string
        return self.json()


async def generate_quote_parameters(
    application: Any,
) -> Generator[QuoteParameters, None, None]:
    # TODO FUTURE we may vary the quote parameters based on the application
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                SELECT provider_uid
                    , provider_name
                    , short_name as provider_short_name
                FROM reference.provider
                WHERE provider_uid NOT IN (
                    SELECT provider_uid
                    FROM mapping.provider_blacklist
                    WHERE agency_uid = %(agency_uid)s
                    AND deleted_at IS NULL
                );
                """,
                {"agency_uid": application.agency_uid},
            )
            async for record in cursor:
                yield QuoteParameters(**record)
