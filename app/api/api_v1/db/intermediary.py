from fastapi import HTTPException
from ksuid import KsuidMs

# from app.api.api_v1.endpoints.application import IntermediaryRequestDTO
from app.utils import db
from psycopg.rows import dict_row


def check_intermediary_in_db(intermediary_uid: str):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            intermediary_record = cur.execute(
                """
                select intermediary_uid
                from reference.intermediary
                where intermediary_uid = %(intermediary_uid)s;
                """,
                {"intermediary_uid": intermediary_uid},
            ).fetchone()

        if not intermediary_record:
            raise HTTPException(
                status_code=404,
                detail=f"unknown intermediary '{intermediary_uid}'",
            )


#   uid: Optional[str]
#     name: Optional[str]
#     address: Optional[address.Address]
#     contact: Optional[Contact]
#     placement: Optional[int] = 1  # numbering starts from the agent
def save_intermediary_to_db(intermediaryDto: any):
    intermediaryDto.uid = f"int_{KsuidMs()}"
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            # TODO discuss if we need placement here?? when i checked it wasnt a column in the db
            cur.execute(
                """
                    insert into reference.intermediary (
                          intermediary_uid
                        , intermediary_name
                        , addresses
                        , contact
                    )
                    values (
                          %(uid)s
                        , %(name)s
                        , %(addresses)s
                        , %(contact)s
                    );
                    """,
                dict(db.jsonize(intermediaryDto)),
            )

            return intermediaryDto.uid
