import os
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
    open=False,
)
