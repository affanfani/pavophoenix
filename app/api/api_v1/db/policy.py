from app.api.api_v1.models.application import Policy
from app.utils import db
from psycopg.rows import dict_row


# TODO flesh this out with the precise logic. Keeping simplified for now
def insert_policy_into_db(policy: Policy) -> None:
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into funnel.application (
                      application_uid
                    , application_type
                    , agency_uid
                    , insured_uid
                    , carrier_uid
                    , please_verify
                    , partner_uid
                )
                values (
                      %(uid)s
                    , %(application_type)s
                    , %(agency_uid)s
                    , %(insured_uid)s
                    , %(carrier_uid)s
                    , %(please_verify)s
                    , %(partner_uid)s
                )
                """,
                {
                    "uid": policy._uid,
                    "application_type": policy.applicationType,
                    "agency_uid": policy.agency._uid,
                    "insured_uid": policy.insured._uid,
                    "carrier_uid": policy.carrier._uid,
                    "please_verify": policy.pleaseVerify,
                    "partner_uid": policy.partner._uid,
                },
            )
            conn.commit()
            return cur.fetchone()
