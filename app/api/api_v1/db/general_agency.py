from psycopg.rows import dict_row


# TODO Will sub out the dicts for class once they have been refactored too. Just makes this easier for now
def find_existing_intermediary(conn, name: str, zip: str, canonical: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        existing_record = cur.execute(
            """
            SELECT intermediary_uid,
                   intermediary_name,
                   intermediary_address,
                   contact
            FROM reference.intermediary
            WHERE intermediary_name = %(intermediary_name)s
              AND left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
              AND intermediary_address ->> 'canonical' = %(canonical)s;
            """,
            {
                "intermediary_name": name,
                "zip": zip,
                "canonical": canonical,
            },
        ).fetchone()
        return existing_record


def update_intermediary_contact(conn, intermediary_uid: str, contact: dict):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            UPDATE reference.intermediary
            SET contact = %(contact)s
            WHERE intermediary_uid = %(intermediary_uid)s;
            """,
            {
                "intermediary_uid": intermediary_uid,
                "contact": contact,
            },
        )


def find_general_agency_by_intermediary_uid(conn, intermediary_uid: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        ga_record = cur.execute(
            """
            SELECT * FROM reference.general_agency
            WHERE intermediary_uid = %(intermediary_uid)s;
            """,
            {"intermediary_uid": intermediary_uid},
        ).fetchone()
        return ga_record


def find_general_agency_by_shortname(conn, shortName: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        short_name_record = cur.execute(
            """
            SELECT *
            FROM reference.general_agency
            WHERE short_name = %(shortName)s;
            """,
            {"shortName": shortName},
        ).fetchone()
        return short_name_record


def insert_intermediary(conn, uid: str, name: str, address: dict, contact: dict):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            INSERT INTO reference.intermediary (
                  intermediary_uid,
                  intermediary_name,
                  intermediary_address,
                  contact
            )
            VALUES (
                  %(intermediary_uid)s,
                  %(name)s,
                  %(address)s,
                  %(contact)s
            );
            """,
            {
                "intermediary_uid": uid,
                "name": name,
                "address": address,
                "contact": contact,
            },
        )


def insert_general_agency(conn, ga_uid: str, intermediary_uid: str, shortName: str):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            """
            INSERT INTO reference.general_agency (
                  ga_uid,
                  intermediary_uid,
                  short_name
            )
            VALUES (
                  %(ga_uid)s,
                  %(intermediary_uid)s,
                  %(shortName)s
            );
            """,
            {
                "ga_uid": ga_uid,
                "intermediary_uid": intermediary_uid,
                "shortName": shortName,
            },
        )
