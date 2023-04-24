from fastapi import HTTPException
from psycopg.rows import dict_row
from app.api.api_v1.models.internal.carrier import CarrierDTO
from app.utils import db
from ksuid import KsuidMs
from typing import Dict, Optional, Any


def save_carrier():
    """
    Apparently this is imported a bunch of places as db.NewCarrier.save_carrier.
    I just figured I'd add it here for now.
    """
    pass


# def save_carrier(newCarrier: NewCarrier) -> str:
#     """Save a new carrier to the database.

#     If the carrier already exists, we don't return anything but make sure to set
#     some fields on the NewCarrier to match what was in the database. // TODO discuss how this
#     not purely functional.

#     """
#     try:
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = find_existing_carrier(cur, newCarrier)
#                 if existing_record:
#                     update_new_carrier_from_existing_record(newCarrier, existing_record)
#                     return

#                 insert_new_carrier(cur, newCarrier)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


# def find_existing_carrier(cur, newCarrier: NewCarrier) -> Optional[Dict[str, Any]]:
#     query = """
#         SELECT carrier_uid, carrier_name, naic_code, carrier_address
#         FROM reference.carrier
#         WHERE naic_code = %(naic_code)s
#             OR (
#                     carrier_name = %(carrier_name)s
#                 AND left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
#                 AND carrier_address ->> 'canonical' = %(canonical)s
#             );
#     """
#     params = {
#         "naic_code": newCarrier.naicCode,
#         "carrier_name": newCarrier.name,
#         "zip": newCarrier.address.zip,
#         "canonical": newCarrier.address.canonical,
#     }
#     return cur.execute(query, params).fetchone()


# def update_new_carrier_from_existing_record(
#     newCarrier: NewCarrier, existing_record: Dict[str, Any]
# ) -> None:
#     newCarrier._uid = existing_record["carrier_uid"]
#     newCarrier.name = existing_record["carrier_name"]
#     newCarrier.naicCode = existing_record["naic_code"]
#     newCarrier.address = existing_record["carrier_address"]


# def insert_new_carrier(cur, newCarrier: NewCarrier) -> None:
#     newCarrier._uid = f"car_{KsuidMs()}"
#     query = """
#         INSERT INTO reference.carrier (carrier_uid, carrier_name, naic_code, carrier_address)
#         VALUES (%(uid)s, %(name)s, %(naicCode)s, %(address)s);
#     """
#     params = {"uid": newCarrier.uid, **dict(db.jsonize(newCarrier))}
#     cur.execute(query, params)


def check_carrier_exists(carrier_uid: str):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            query = """
                SELECT carrier_uid
                FROM reference.carrier
                WHERE carrier_uid = %(carrier_uid)s;
            """
            params = {"carrier_uid": carrier_uid}
            carrier = cur.execute(query, params).fetchone()
            if not carrier:
                raise HTTPException(
                    status_code=404, detail=f"Carrier {carrier_uid} not found"
                )


#  uid: Optional[str]
#     name: str
#     naicCode: str
#     address: address.Address
def insert_carrier_from_dto_into_db(carrierDTO: CarrierDTO):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            carrierDTO.uid = f"car_{KsuidMs()}"
            query = """
                INSERT INTO reference.carrier (carrier_uid, carrier_name, naic_code, carrier_address)
                VALUES (%(uid)s, %(name)s, %(naicCode)s, %(address)s);
            """

            cur.execute(
                query,
                dict(db.jsonize(carrierDTO)),
            )
            return carrierDTO.uid
