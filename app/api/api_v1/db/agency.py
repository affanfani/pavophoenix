import logging
import os
from fastapi import HTTPException

from ksuid import KsuidMs
from app.api.api_v1.models.internal.NewAgency import AgencyForXML
from app.utils import address, db
from psycopg.rows import dict_row


# def save_new_agency(new_agency: NewAgency) -> None:
#     try:
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 # check for pre-existing exact match before inserting a new record
#                 # NOTE we do *not* check the contact info or the mailing address
#                 # we also don't have a PATCH for those; they just have to contact us
#                 # TODO benjamin review below code to make sure my logic aint too funny.
#                 existing_record = cur.execute(
#                     """
#                         SELECT * FROM reference.agency
#                         WHERE agency_name = %s
#                             AND (ga_uid = %s )
#                             AND left(addresses #>> '{business, zip}', 5) = left(%s, 5)
#                             AND addresses #>> '{business, canonical}' = %s;
#                     """,
#                     (
#                         new_agency.name,
#                         new_agency.generalAgency,
#                         new_agency.addresses.business.zip,
#                         new_agency.addresses.business.canonical,
#                     ),
#                 ).fetchone()
#                 # if one exists, return the existing record silently in test environments
#                 # or fail in production; we do not want to return other GAs' UIDs
#                 if existing_record:
#                     if os.environ.get("PRODUCTION"):
#                         raise ValueError(
#                             f"agency already exists: {new_agency.json(indent=4)}"
#                         )
#                     new_agency._uid = existing_record["agency_uid"]
#                     new_agency.name = existing_record["agency_name"]
#                     new_agency.addresses = address.EntityAddresses(
#                         **existing_record["addresses"]
#                     )
#                     new_agency.contact = existing_record["contact"]
#                     new_agency.generalAgency = existing_record["ga_uid"]
#                     return

#                 # otherwise, add an agency record and return the new record
#                 new_agency._uid = f"agcy_{KsuidMs()}"
#                 query_params = dict(db.jsonize(new_agency))
#                 query = """
#                     insert into reference.agency (
#                         agency_uid
#                         , agency_name
#                         , addresses
#                         , contact
#                 """
#                 if new_agency.generalAgency:
#                     query += ", ga_uid"
#                 query += """
#                     )
#                     values (
#                         %(uid)s
#                         , %(name)s
#                         , %(addresses)s
#                         , %(contact)s
#                 """
#                 if new_agency.generalAgency:
#                     query += ", %(generalAgency)s"
#                 query += """
#                     );
#                     """
#                 cur.execute(query, {"uid": new_agency.uid, **query_params})
#     except Exception as e:
#         logging.error(f"An error occurred: {e}")
#         raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


def get_agency_for_xml_from_db(agency_uid: str) -> AgencyForXML:
    try:
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                agency_record = cur.execute(
                    """
                        SELECT * FROM reference.agency
                        WHERE agency_uid = %s;
                    """,
                    (agency_uid,),
                ).fetchone()
                if not agency_record:
                    raise HTTPException(
                        status_code=404, detail=f"An error occurred: {e}"
                    )
                uid = agency_record["agency_uid"]
                name = agency_record["agency_name"]
                addresses = address.EntityAddresses(**agency_record["addresses"])
                contact = agency_record["contact"]
                return AgencyForXML(
                    uid=uid, name=name, addresses=addresses, contact=contact
                )
    except Exception as e:
        logging.error(f"An error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


# Check if agency with given id exists
def check_agency_agency_exists(agency_id: str) -> bool:
    try:
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    """
                        SELECT * FROM reference.agency
                        WHERE agency_uid = %s;
                    """,
                    (agency_id,),
                ).fetchone()
                if not existing_record:
                    raise HTTPException(
                        status_code=404, detail=f"An error occurred: {e}"
                    )
                # else:
                #     return False
    except Exception as e:
        logging.error(f"An error occurred: {e}")
        raise HTTPException(status_code=500, detail=f"An error occurred: {e}")


# In DB
# agency_uid
# agency_name
# addresses - needs to be mapped.
# contact
# ga_uid

# agency = {
#             "TerritoryID": SkipValue,
#             "Name": application.agency.name,
#             "SearchCode": SkipValue,  # application.agency.searchCode, ## for now we have no search code for Pavo
#             "ContactName": application.agency.contact.name,
#             "Phone": application.agency.contact.phone,
#             "Fax": application.agency.contact.fax,
#             "Email": application.agency.contact.email,
#             "Address1": application.agency.addresses.business.address1,
#             "Address2": application.agency.addresses.business.address2,
#             "City": application.agency.addresses.business.city,
#             "State": application.agency.addresses.business.state.value,
#             "Zip": application.agency.addresses.business.zip,
#             "ExternalCompanyGuid": SkipValue,
#             "AddIfNotFound": True,
#         }


# Returns a dict in the above format based on the data from DB
def get_agency_from_db_for_quote(agency_uid: str):
    agency_uid
