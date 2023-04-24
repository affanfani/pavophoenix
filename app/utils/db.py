import os, re, json, decimal, datetime, typing
from psycopg_pool import ConnectionPool
from ..api.api_v1.models import base


def create_pool() -> ConnectionPool:
    pool = ConnectionPool(
        f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
        open=False,
    )
    return pool


pool = create_pool()
camel_case_pattern = re.compile(r"(?<!^)(?=[A-Z])")


def camel_to_snake(s: str) -> str:
    # basic converter: see https://stackoverflow.com/a/1176023
    return camel_case_pattern.sub("_", s).lower()


class DBEncoder(json.JSONEncoder):
    # https://stackoverflow.com/a/3885198
    def default(self, o):
        if isinstance(o, decimal.Decimal) or isinstance(o, datetime.date):
            return str(o)
        return json.JSONEncoder.default(self, o)


def jsonize(
    obj: base.PavoBase,
    include: list = [
        "contact",
        "ga_uid",
        "dba",
        "policyNumber",
        "policyTermUnit",
        "fees",
        "minimumEarnedPercent",
        "daysToCancel",
        "hasShortRateTerms",
        "hasFilings",
        "customGuid",
    ],
    ignore: list = ["mapping"],
) -> tuple[str, typing.Any]:
    """Given a dictionary, gets that dict ready for database insertion.
    (This is a generator, and yields key-value pairs as tuple.)
    If the input dictionary is nested, any keys that are themselves dictionaries or lists are written to JSON.
    Some keys are ignored, since they're not actually needed for the DB.
    Others are added if not found, since they're sometimes missing but needed for the DB.
    The generator also includes canonical address representations when applicable, since they're otherwise left out.
    """
    d = obj.dict()
    for k, v in d.items():
        # include canonical address representations
        if k == "address":
            address = getattr(obj, k)
            if not address:
                continue
            try:
                v["canonical"] = address.canonical
            except AttributeError:
                pass
        elif k == "addresses":
            addresses = getattr(obj, k)
            for kind in ["business", "mailing", "risk"]:
                if kind in v and v[kind] is not None:
                    address = getattr(addresses, kind)
                    try:
                        v[kind]["canonical"] = address.canonical
                    except AttributeError:
                        pass
        # yield key-value pairs
        if k in ignore:
            continue

        elif isinstance(v, dict) or isinstance(v, list):
            yield k, json.dumps(v, cls=DBEncoder)
        else:
            yield k, v

    for k in include:
        if k not in d:
            yield k, None
