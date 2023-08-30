import json, datetime, decimal, asyncio
from pathlib import Path
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from ...app.utils import params

relative_folder_location = "phoenix/tests/benjamin/dumps"


def main():
    asyncio.run(async_main())


async def async_main():
    dump = await get_it_all()
    dump_to_file(dump, relative_folder_location)


async def get_it_all():
    dump = {}

    pool = await get_pool()
    with pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            table_info_rows = cur.execute(
                """
                select table_schema, table_name
                from information_schema.tables
                where table_type = 'BASE TABLE'
                    and table_schema not in ('information_schema', 'pg_catalog', 'public');
                """
            ).fetchall()
            for table_info in table_info_rows:
                table = cur.execute(
                    sql.SQL("select * from {table_schema}.{table_name};").format(
                        **{k: sql.Identifier(v) for k, v in table_info.items()}
                    )
                ).fetchall()
                if table_info["table_schema"] not in dump:
                    dump[table_info["table_schema"]] = {}
                dump[table_info["table_schema"]][table_info["table_name"]] = [
                    {k: get_object(v) for k, v in row.items()} for row in table
                ]
    return dump


async def get_pool() -> ConnectionPool:
    parameters = ["dbUser", "dbPassword", "dbHost"]
    dbParams = await params.get_parameters(parameters)
    assert set(parameters) == set(
        dbParams
    ), "able to retrieve all database connection parameters"
    return ConnectionPool(
        f"postgresql://{dbParams['dbUser']}:{dbParams['dbPassword']}@{dbParams['dbHost']}:5432"
    )


def get_object(o):
    if not isinstance(o, str):
        return o

    if (o.startswith("[") and o.endswith("]")) or (
        o.startswith("{") and o.endswith("}")
    ):
        return json.loads(o)

    return o


def dump_to_file(obj, relative_folder_location: str):
    folder = Path(relative_folder_location)
    folder.mkdir(parents=True, exist_ok=True)

    now = datetime.datetime.now()
    filename = now.strftime("%Y%m%d-%H%M")
    with open(folder / filename, "w+") as f:
        json.dump(obj, f, indent=4, cls=DBEncoder)


class DBEncoder(json.JSONEncoder):
    # https://stackoverflow.com/a/3885198
    def default(self, o):
        if isinstance(o, decimal.Decimal) or isinstance(o, datetime.date):
            return str(o)

        return json.JSONEncoder.default(self, o)


if __name__ == "__main__":
    main()
