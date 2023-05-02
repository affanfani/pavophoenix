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
    async with db.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                # TODO remove or alter the WHERE condition
                # as we test more providers
                """
                select provider_uid
                    , provider_name
                    , short_name as provider_short_name
                from reference.provider
                where short_name in ('stetson');
                """
            )  # where short_name in ('stetson', 'capital');
            async for record in cursor:
                yield QuoteParameters(**record)
