from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg.rows import dict_row

# from app.api.api_v1.endpoints.application import (
#     InsuredRequestDTO,
# )
from app.utils import db


# If this clears we just carry on.
async def check_insured_in_db(insured_uid: str):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            # Only need to check it exists
            insured_record = cur.execute(
                """
                select insured_uid
                from reference.partner
                where insured_uid = %(insured_uid)s;
                """,
                {"insured_uid": insured_uid},
            ).fetchone()

        if not insured_record:
            raise HTTPException(
                status_code=404,
                detail=f"unknown insured '{insured_uid}'",
            )


#   uid: Optional[str]
#     name: str
#     dba: Optional[str]
#     addresses: address.InsuredAddresses
#     contact: Contact
async def save_insured_to_db(insuredDTO: any):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            # Insert the insured
            insuredDTO.uid = f"insd_{KsuidMs()}"
            cur.execute(
                """
                    insert into reference.insured (
                          insured_uid
                        , insured_name
                        , dba
                        , addresses
                        , contact
                    )
                    values (
                          %(uid)s
                        , %(name)s
                        , %(dba)s
                        , %(addresses)s
                        , %(contact)s
                    );
                    """,
                dict(db.jsonize(insuredDTO)),
            )
