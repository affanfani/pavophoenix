from fastapi import HTTPException
from psycopg.rows import dict_row
from ksuid import KsuidMs

from ..models.carrier import CarrierDTO
from app.utils import db


def save_carrier():
    """
    Apparently this is imported a bunch of places as db.NewCarrier.save_carrier.
    I just figured I'd add it here for now.
    """
    pass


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
