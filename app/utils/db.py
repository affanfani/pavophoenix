from typing import Iterable, Optional
from psycopg import sql
from psycopg_pool import AsyncConnectionPool
from . import params

import asyncio
from typing import Iterable, Optional
from psycopg import sql
from psycopg_pool import AsyncConnectionPool
from . import params
import asyncio
from typing import Iterable, Optional
from psycopg import sql
from psycopg_pool import AsyncConnectionPool
from . import params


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
        dbParams = await params.get_parameters(parameters)
        assert set(parameters) == set(
            dbParams
        ), "able to retrieve all database connection parameters"

        cls.pool = AsyncConnectionPool(
            f"postgresql://{dbParams['dbUser']}:{dbParams['dbPassword']}@{dbParams['dbHost']}:5432",
            open=False,
        )
        await cls.pool.open()
        return cls.pool

    @classmethod
    async def _cleanup(cls):
        loop = asyncio.get_event_loop()
        if cls.pool is not None:
            await cls.pool.close()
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


# pool = create_pool()

# # Feedback dump
# Overall, the code seems to be a reasonable implementation of a custom DB layer. However, there are a few things to consider that could help improve performance:

#     Connection pool opening: The AsyncConnectionPool is created with the open=False parameter, which means the connections are not established when the pool is created. It's recommended to open the connections at startup by setting open=True or calling await pool.open() after the pool is created. This way, the connections are ready when the first request arrives, reducing the initial connection overhead.

#     Environment variables: You are directly using environment variables in the connection string, which could cause issues if they are not set or have unexpected values. Consider validating and assigning these variables to constants at the beginning of your script.

#     Error handling: In the insert and update functions, you are raising a TypeError if the fields cannot be coerced to a list. It is better to handle this error more gracefully by logging a meaningful message and, if needed, returning a relevant HTTP response to the user.

#     Prepared statements: Prepared statements can help improve performance by reducing the overhead of parsing SQL statements. You can use the prepare method available in psycopg to prepare your SQL statements, then execute them with the provided parameters.

#     Query optimization: Although not directly related to the custom DB layer, make sure to analyze and optimize the queries generated by the insert and update functions. You can use tools like EXPLAIN and EXPLAIN ANALYZE in PostgreSQL to understand the performance of your queries.

# Remember that these suggestions are general recommendations, and the actual impact on performance may vary depending on your specific use case. Test and measure the improvements after each change to ensure it positively affects your application's performance.
