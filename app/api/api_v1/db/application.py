from typing import Dict, Optional, List
import json
from typing import Any, Optional
from ksuid import KsuidMs
from app.api.api_v1.models.NewApplication import NewApplication
from app.utils import db
from psycopg.rows import dict_row

from app.utils.models import (
    NewPolicy,
    RequestCarrier,
)


def create_new_application(data: NewApplication) -> NewApplication:
    uid = f"app_{KsuidMs()}"
    partner_uid = check_partner(data.partner)
    ga = check_agency(data.agency)
    check_policies_carrier(data.policies, data.carrier)
    please_verify = extract_please_verify(data.policies)
    create_application_record(
        data=data, uid=uid, ga=ga, please_verify=please_verify, partner_uid=partner_uid
    )
    # Create a new NewApplication instance with updated data
    updated_data = data.dict()
    updated_data.update(
        {
            "_uid": uid,
            "_partner_uid": partner_uid,
            "_ga": ga,
            "_pleaseVerify": please_verify,
        }
    )
    new_application = NewApplication(**updated_data)
    # TODO benjamin i have no idea why it wouldnt work with only the above line being returned directly i need to set them explicitly for some reason?
    new_application._uid = uid
    new_application._partner_uid = partner_uid
    new_application._ga = ga
    new_application._pleaseVerify = please_verify
    return new_application


def create_application_record(
    data: NewApplication,
    uid: str,
    partner_uid: Optional[str],
    ga: Optional[str],
    please_verify: Optional[Dict[str, Any]] = None,
):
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
                    , %(type)s
                    , %(agency)s
                    , %(insured_uid)s
                    , %(carrier_uid)s
                    , %(pleaseVerify)s
                    , %(partner_uid)s
                )
                """,
                {
                    "uid": uid,
                    "type": data.type,
                    "agency": data.agency,
                    "insured_uid": data.insured.uid,
                    "carrier_uid": None if not data.carrier else data.carrier.uid,
                    "pleaseVerify": json.dumps(please_verify),
                    "partner_uid": partner_uid,
                },
            )


def check_partner(partner: Optional[str]) -> Optional[str]:
    if not partner:
        return None

    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            partner_record = cur.execute(
                """
                select partner_uid
                from reference.partner
                where partner_name = %(partner)s
                    or short_name = %(partner)s;
                """,
                {"partner": partner},
            ).fetchone()

    if not partner_record:
        raise ValueError(f"unknown partner '{partner}'")

    return partner_record["partner_uid"]


def check_agency(agency: str) -> Optional[str]:
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            agency_record = cur.execute(
                """
                select agency_uid, ga_uid
                from reference.agency
                where agency_uid = %(agency)s;
                """,
                {"agency": agency},
            ).fetchone()

    if not agency_record:
        raise ValueError(f"agency '{agency}' does not exist")

    return agency_record["ga_uid"]


def check_policies_carrier(
    policies: List[NewPolicy], carrier: Optional[RequestCarrier]
):
    if carrier:
        return

    if any(p.carrierSameAsApplication for p in policies):
        raise ValueError(
            "if carrier is not specified at the application level, "
            "it must be specified for each policy. "
            "please resubmit."
        )


def extract_please_verify(policies: List[NewPolicy]) -> Dict[str, Any]:
    return {f"/policy/{policy.uid}": policy.pleaseVerify for policy in policies}


def create_application_in_db_required_fields_only(application: any) -> str:
    uid = f"app_{KsuidMs()}"
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                insert into funnel.application (
                      application_uid
                    , application_type
                    , agency_uid
                    
                )
                values (
                      %(uid)s
                    , %(type)s
                    , %(agency)s
                    
                )
                """,
                {
                    "uid": uid,
                    "type": application.type,
                    "agency": application.agency,
                    "insured_uid": application.insured.uid,
                },
            )
    return uid
