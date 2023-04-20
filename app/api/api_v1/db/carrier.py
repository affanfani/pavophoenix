from fastapi import HTTPException
from psycopg.rows import dict_row
from app.api.api_v1.models.carrier import Carrier, NewCarrierDTO
from app.utils import db
from ksuid import KsuidMs
from typing import Dict, Optional, Any


def save_carrier(carrier: Carrier) -> str:
    """Save a new carrier to the database.

    If the carrier already exists, we don't return anything but make sure to set
    some fields on the NewCarrier to match what was in the database. // TODO discuss how this
    not purely functional.

    """
    carrier._uid = f"car_{KsuidMs()}"
    try:
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # TODO im not super happy with this whole if it exists thats cool with us logic. Its a bit of a relic of the old system pre refactor
                # existing_record = find_existing_carrier(cur, carrier)
                # if existing_record:
                #     update_carrier_from_existing_record(carrier, existing_record)
                #     return

                insert_new_carrier(cur, carrier)
    except Exception as e:
        print("ERROR SAVING CARRIER")
        print(e)
        raise HTTPException(
            status_code=500, detail=f"An error occurred saving carrier: {e}"
        )


def find_existing_carrier(cur, carrier: Carrier) -> Optional[Dict[str, Any]]:
    query = """
        SELECT carrier_uid, carrier_name, naic_code, carrier_address
        FROM reference.carrier
        WHERE naic_code = %(naic_code)s
            OR (
                    carrier_name = %(carrier_name)s
                AND left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
                AND carrier_address ->> 'canonical' = %(canonical)s
            );
    """
    params = {
        "naic_code": carrier.naicCode,
        "carrier_name": carrier.name,
        "zip": carrier.address.zip,
        "canonical": carrier.address.canonical,
    }
    return cur.execute(query, params).fetchone()


def find_carrier_by_uid(uid: str) -> Carrier:
    try:
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                query = """
                    SELECT carrier_uid, carrier_name, naic_code, carrier_address
                    FROM reference.carrier
                    WHERE carrier_uid = %(uid)s;
                """
                params = {"uid": uid}
                existing_record = cur.execute(query, params).fetchone()
                if existing_record:
                    return create_carrier_from_db_record(existing_record)
                else:
                    raise HTTPException(status_code=404, detail=f"Carrier not found")
    except Exception as e:
        print("ERROR FINDING CARRIER with ID" + uid)
        print(e)
        raise HTTPException(status_code=404, detail=f"Couldn't find carrier {e}")


def create_carrier_from_db_record(record: dict) -> Carrier:
    carrier = Carrier(
        name=record["carrier_name"],
        naicCode=record["naic_code"],
        address=record["carrier_address"],
    )
    carrier.uid = record["carrier_uid"]
    return carrier


def update_carrier_from_existing_record(
    carrier: Carrier, existing_record: Dict[str, Any]
) -> None:
    carrier.uid = existing_record["carrier_uid"]
    carrier.name = existing_record["carrier_name"]
    carrier.naicCode = existing_record["naic_code"]
    carrier.address = existing_record["carrier_address"]


# TODO we are not always consistent with when we return something vs when we mutate
# The passed in object. We should be consistent.
def insert_new_carrier(cur, newCarrier: Carrier) -> None:
    newCarrier._uid = f"car_{KsuidMs()}"
    query = """
        INSERT INTO reference.carrier (carrier_uid, carrier_name, naic_code, carrier_address)
        VALUES (%(uid)s, %(name)s, %(naicCode)s, %(address)s);
    """
    params = {"uid": newCarrier.uid, **dict(db.jsonize(newCarrier))}
    cur.execute(query, params)
