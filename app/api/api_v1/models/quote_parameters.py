from typing import Generator
from psycopg.rows import dict_row
from app.utils import db
from . import base


class QuoteParameters(base.PavoBase):
    provider_name: str
    provider_short_name: str
    provider_uid: str
    dto: str
    # may have more parameters in the future
    # like down payment percentage
    # or number of payments


async def generate_quote_parameters(application) -> Generator[QuoteParameters]:
    # TODO FUTURE we may vary the quote parameters based on the application
    # maybe we'd do the import within the function definition to avoid circular imports
    # feel free to axe this for now if it makes trouble
    from . import application as app

    # NOTE otherwise it's pretty simple
    with db.pool.connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            providers = cursor.execute(
                """
                select provider_uid
                    , provider_name
                    , short_name as provider_short_name
                    , dto
                from reference.provider
                """
            ).fetchall()
    assert providers is not None, "reference.provider table should be populated"
    for provider in providers:
        yield QuoteParameters(**provider)
