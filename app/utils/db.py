import os
from typing import Iterable, Optional
from psycopg import sql
from psycopg_pool import AsyncConnectionPool


def create_pool() -> AsyncConnectionPool:
    pool = AsyncConnectionPool(
        f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
        open=False,
    )
    return pool


def insert(
    fields: Iterable, schema: str, table: str, returning: Optional[str] = None
) -> sql.Composed:
    try:
        fields = list(fields)
    except:
        raise TypeError("fields cannot be coerced to a list")

    sql_fields = sql.SQL(", ").join([sql.Identifier(field) for field in fields])
    sql_values = sql.SQL(", ").join([sql.Placeholder(name=field) for field in fields])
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


def update(fields: Iterable, uid_field: str, schema: str, table: str) -> sql.Composed:
    """Write a query to update a table. Fields *includes* uid_field."""
    try:
        update_fields = list(fields)
    except:
        raise TypeError("fields cannot be coerced to a list")

    update_fields.remove(uid_field)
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


pool = create_pool()
