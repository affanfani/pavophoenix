import os
from psycopg_pool import ConnectionPool


def create_pool() -> ConnectionPool:
    pool = ConnectionPool(
        f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
        open=False,
    )
    return pool


def destroy_pool(pool: ConnectionPool) -> None:
    pool = None
    return


pool = create_pool()
