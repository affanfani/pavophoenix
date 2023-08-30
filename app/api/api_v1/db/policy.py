import json
from ksuid import KsuidMs
from psycopg.rows import dict_row

# from app.api.api_v1.models.policy import NewPolicy

# from app.api.api_v1.endpoints.application import PolicyRequestDTO
from app.utils import db

#  carrierSameAsApplication: bool
#     policyNumber: str
#     lob: str
#     intermediariesSameAsApplication: bool
#     inceptionDate: str
#     expirationDate: str
#     policyTermUnit: str
#     policyTerm: int
#     premium: int
#     fees: list[dict[str, str]]  # Note we arent even enforcing this too much
#     customGUID: str

# DB Fields
#    policy_uid
#    application_uid
#    lob_uid
#    inception_date
#    expiration_date
#    policy_term_unit
#    policy_term
#    premium optional
#    fees optional
#    custom_guid optional


# def save_new_policy_to_db(newPolicy: NewPolicy):
#     with db.pool.connection() as conn:
#         with conn.cursor(row_factory=dict_row) as cur:
#             # intermediaries are left for application __init__
#             # application __init__ also checks that carrier is set somewhere, if left out here
#             cur.execute(
#                 """
#                     insert into funnel.policy (
#                           policy_uid
#                         , application_uid
#                         , carrier_same_as_application
#                         , carrier_uid
#                         , policy_number
#                         , lob_uid
#                         , intermediaries_same_as_application
#                         , inception_date
#                         , expiration_date
#                         , policy_term
#                         , policy_term_unit
#                         , premium
#                         , fees
#                         , minimum_earned_percent
#                         , days_to_cancel
#                         , has_short_rate_terms
#                         , has_filings
#                         , custom_guid
#                         , please_verify
#                     )
#                     values (
#                           %(uid)s
#                         , %(application_uid)s
#                         , %(carrierSameAsApplication)s
#                         , %(carrier_uid)s
#                         , %(policyNumber)s
#                         , %(lob_uid)s
#                         , %(intermediariesSameAsApplication)s
#                         , %(inceptionDate)s
#                         , %(expirationDate)s
#                         , %(policyTerm)s
#                         , %(policyTermUnit)s
#                         , %(premium)s
#                         , %(fees)s
#                         , %(minimumEarnedPercent)s
#                         , %(daysToCancel)s
#                         , %(hasShortRateTerms)s
#                         , %(hasFilings)s
#                         , %(customGUID)s
#                         , %(pleaseVerify)s
#                     );
#                     """,
#                 {
#                     "uid": newPolicy.uid,
#                     "application_uid": newPolicy.application_uid,
#                     "carrier_uid": None
#                     if not newPolicy.carrier
#                     else newPolicy.carrier.uid,
#                     "lob_uid": newPolicy.lob_uid,
#                     "pleaseVerify": None
#                     if not newPolicy.pleaseVerify
#                     else json.dumps(newPolicy.pleaseVerify),
#                     **dict(db.jsonize(newPolicy)),
#                 },
#             )


def save_policies_to_db(application_uid: str, policies: list[any]):
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            policy_uids = []
            for policy in policies:
                policy_uid = f"pol_{KsuidMs()}"
                policy_uids.append(policy_uid)
                jsonFees = json.dumps(policy.fees)
                cur.execute(
                    """
                        insert into funnel.policy (
                                policy_uid
                                , application_uid
                                , lob_uid
                                , inception_date
                                , expiration_date
                                , policy_term_unit
                                , policy_term
                                , premium
                                , fees
                                , custom_guid
                        )
                        values (
                                %(policy_uid)s
                                , %(application_uid)s
                                , %(lob_uid)s
                                , %(inception_date)s
                                , %(expiration_date)s
                                , %(policy_term_unit)s
                                , %(policy_term)s
                                , %(premium)s
                                , %(fees)s
                                , %(custom_guid)s
                        )
                    """,
                    {
                        "policy_uid": policy_uid,
                        "application_uid": application_uid,
                        # "lob_uid": policies.lob TODO tidy this up for now its always this one ,
                        # In the future we need to retrieve this ID.
                        "lob_uid": "lob_2NhNKTOm140PHTjp7qNCFrj7Sbu",
                        "inception_date": policy.inceptionDate,
                        "expiration_date": policy.expirationDate,
                        "policy_term_unit": policy.policyTermUnit,
                        "policy_term": policy.policyTerm,
                        "premium": policy.premium,
                        "fees": jsonFees,
                        "custom_guid": policy.customGUID,
                    },
                )
                conn.commit()
    return policy_uids
