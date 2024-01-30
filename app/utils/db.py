import asyncio
import os
from typing import Iterable, Optional

from psycopg import sql
from psycopg_pool import AsyncConnectionPool

from app.utils import params
from aws_lambda_powertools.logging import Logger

logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))

class DatabaseUtil:
    _instance = None
    pool = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(DatabaseUtil, cls).__new__(cls)

            loop = asyncio.get_event_loop()
            loop.run_until_complete(cls.create_pool())

        return cls._instance

    @classmethod
    async def create(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseUtil, cls).__new__(cls)

            await cls.create_pool()

        return cls._instance

    @classmethod
    async def create_pool(cls) -> AsyncConnectionPool:
        if cls.pool is not None:
            return cls.pool

        parameters = ["dbUser", "dbPassword", "dbHost"]
        dbUser = os.environ.get("DB_USER")
        dbPassword = os.environ.get("DB_PASSWORD")
        dbHost = os.environ.get("DB_HOST")
        logger.info("print db connection string")
        logger.info(f"postgresql://{dbUser}:{dbPassword}@{dbHost}:5432")

        # Assert all the above where set
        assert all(
            [dbUser, dbPassword, dbHost]
        ), f"Missing one or more of the following parameters: {parameters}"

        cls.pool = AsyncConnectionPool(
            f"postgresql://{dbUser}:{dbPassword}@{dbHost}:5432",
            open=False,
        )
        await cls.pool.open()
        return cls.pool

    @classmethod
    async def _cleanup(cls):
        # loop = asyncio.get_event_loop()
        if cls.pool is not None:
            await cls.pool.close()
            cls.pool = None
        # loop.run_until_complete(cls.close_pool())
        # Change to async

    @classmethod
    async def close_pool(cls):
        if cls.pool:
            await cls.pool.close()
            # logger.info("Database pool closed")
            cls.pool = None
            # logger.info("Database pool destroyed")

    # @classmethod
    # async def _cleanup(cls):
    #     if cls.pool is not None:
    #         await cls.pool.close()
    #         cls.pool = None

    @classmethod
    def insert(
        cls, fields: Iterable, schema: str, table: str, returning: Optional[str] = None
    ) -> sql.Composed:
        try:
            fields = list(fields)
        except:
            raise TypeError("fields cannot be coerced to a list")

        sql_fields = sql.SQL(", ").join([sql.Identifier(field) for field in fields])
        sql_values = sql.SQL(", ").join(
            [sql.Placeholder(name=field) for field in fields]
        )
        returning_clause = (
            sql.SQL("")
            if returning is None
            else sql.SQL(" RETURNING ") + sql.SQL(returning)
        )

        sql_statement = sql.SQL(
            """
            INSERT INTO {}.{} ({})
            VALUES ({}){};
            """
        ).format(
            sql.Identifier(schema),
            sql.Identifier(table),
            sql_fields,
            sql_values,
            returning_clause,
        )

        return sql_statement

    @classmethod
    def update(
        cls, from_record: dict, uid_field: str, schema: str, table: str
    ) -> sql.Composed:
        """
        Write a query to update a table.
        `from_record` is a dictionary-style partial or full record, and *includes* uid_field.
        Any null values (Nones) in that record will be left out of the update query.
        """
        # TODO ummmmm don't have a way to *unset* a field.
        # if it's None it gets left out of the update query altogether.
        update_fields = [
            k for k, v in from_record.items() if v is not None and k != uid_field
        ]
        update_lines = sql.SQL("\n  , ").join(
            [
                sql.SQL("{} = {}").format(
                    sql.Identifier(field), sql.Placeholder(name=field)
                )
                for field in update_fields
            ]
        )
        sql_statement = sql.SQL(
            """
            update {}.{}
            set {}
            where {} = {};
            """
        ).format(
            sql.Identifier(schema),
            sql.Identifier(table),
            update_lines,
            sql.Identifier(uid_field),
            sql.Placeholder(uid_field),
        )
        return sql_statement

    # A ping function for pinging the database connection and validating that the pool is working
    async def ping(cls):
        async with cls.pool.connection() as conn:
            with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                await cur.fetchone()
                await cur.close()
        return True
