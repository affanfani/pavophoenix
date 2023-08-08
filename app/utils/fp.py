# TODO WARNING this file has been gutted haha
import zeep
from app.api.api_v1.db.agency import get_agency_for_xml_from_db

# from app.api.api_v1.endpoints.application import ApplicationRequestDTO, PolicyRequestDTO


# from app.api.api_v1.endpoπints.application import InternalApplication
from . import models, io, db
from psycopg.rows import dict_row
from zeep.xsd import SkipValue
from lxml import etree


# application_level_fees = {f: SkipValue for f in models.ApplicationLevelFeeType}
# for f in application.fees:
#     application_level_fees[f.type] = str(f.amount)


def get_policy_for_quote_request(
    policy: any,
    provider: str = "Stetson",
    application: any = None,
) -> dict:
    # BENJAMIN have commented out as not sure the payload i have setup for testing has enough for me to generate these for now.
    # They are hard coded below.
    # policy_level_fees = {f: SkipValue for f in models.PolicyLevelFeeType}
    # for f in policy.fees:
    #     policy_level_fees[f.type] = str(f.amount)
    # NOTE per Capital, all carriers and intermediaries must have a company name and zip
    # for others I'm allowing SkipValue below (for the moment)
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pc.carrier_name  
                    , pc.addresses     
                    , pc.contact       
                    , pc.carrier_creds 
                from mapping.provider_carrier pc
                    join reference.provider p
                        on pc.provider_uid = p.provider_uid
                where pc.carrier_uid = %(carrier_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                {"carrier_uid": application.carrier.uid},
            ).fetchone()
            address = properties.get("addresses").get("business")
            contact = properties.get("contact") or {}
            search_code = properties.get("carrier_creds").get("searchCode")
    insurance_company = {}
    # TODO not only is this entire section temporary till we do multi-quotes properly
    # but in particular this section only adds one GA from the first intermediary (no broker handling)
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pi.intermediary_name  
                    , pi.addresses     
                    , pi.contact       
                    , pi.intermediary_creds 
                from mapping.provider_intermediary pi
                    join reference.provider p
                        on pi.provider_uid = p.provider_uid
                where pi.intermediary_uid = %(intermediary_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                # {"intermediary_uid": policy.intermediaries[0].uid}, BENJAMIN i changed this too for a wee hard codee. Need to add logic here to check if "SameasAPPLICATION flag was set."
                {"intermediary_uid": application.intermediaries[0].uid},
            ).fetchone()
            address = properties.get("addresses").get("business")
            contact = properties.get("contact") or {}
            search_code = properties.get("intermediary_creds").get("searchCode")
    general_agency = {}
    with db.pool.connection() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            properties = cur.execute(
                """
                select pl.lob_alias 
                from mapping.provider_lob pl
                    join reference.provider p
                        on pl.provider_uid = p.provider_uid
                where pl.lob_uid = %(lob_uid)s
                    and p.provider_name like 'Stetson%%'
                """,
                {"lob_uid": policy.lob_uid},
            ).fetchone()
            lob = properties.get("lob_alias")
    if provider == "Stetson":
        policy_dict = {}
        return policy_dict
    else:
        return {}
