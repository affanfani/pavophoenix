import os, json
from pathlib import Path
from typing import Optional
from ksuid import KsuidMs
from postal.expand import expand_address
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    f"postgresql://{os.environ.get('DB_USER')}:{os.environ.get('DB_PWORD')}@{os.environ.get('DB_HOST')}:5432",
    open=False,
)


def main():
    pool.open()
    with pool.connection() as conn:
        with conn.cursor() as cur:
            # create DB objects
            ddl = Path(__file__).with_name("ddl.sql").read_text()
            cur.execute(ddl)

            # partners
            with open(Path(__file__).with_name("partners.json"), "r") as f:
                partners = json.load(f)
            for partner_name, partner_creds in partners.items():
                partner_uid = f"part_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.partner (partner_uid, partner_name, partner_creds)
                    values (%(partner_uid)s, %(partner_name)s, %(partner_creds)s);
                    """,
                    {
                        "partner_uid": partner_uid,
                        "partner_name": partner_name,
                        "partner_creds": json.dumps(partner_creds),
                    },
                )

            # channels (Dais)
            channel_uid = f"chan_{KsuidMs()}"
            cur.execute(
                """
                insert into reference.channel (channel_uid, channel_name)
                values (%(channel_uid)s, 'Dais');
                """,
                {"channel_uid": channel_uid},
            )

            # lines of business
            with open(Path(__file__).with_name("lobs.json"), "r") as f:
                lobs = json.load(f)
            for lob_name, lob_info in lobs.items():
                lob_uid = f"lob_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.lob (lob_uid, lob_name)
                    values (%(lob_uid)s, %(lob_name)s);
                    """,
                    {"lob_uid": lob_uid, "lob_name": lob_name},
                )
                for partner_name, lob_alias in lob_info.items():
                    partner_uid = cur.execute(
                        "select partner_uid from reference.partner where partner_name = %(partner_name)s",
                        {"partner_name": partner_name},
                    ).fetchone()[0]
                    cur.execute(
                        """
                        insert into mapping.partner_lob (partner_uid, lob_uid, lob_alias)
                        values (%(partner_uid)s, %(lob_uid)s, %(lob_alias)s);
                        """,
                        {
                            "partner_uid": partner_uid,
                            "lob_uid": lob_uid,
                            "lob_alias": lob_alias,
                        },
                    )

            # agencies
            with open(Path(__file__).with_name("agencies.json"), "r") as f:
                agencies = json.load(f)
            for agency in agencies:
                agency_uid = f"agcy_{KsuidMs()}"
                add_canonical(agency)
                cur.execute(
                    """
                    insert into reference.agency (
                          agency_uid
                        , agency_name
                        , addresses
                        , contact
                    )
                    values (
                          %(agency_uid)s
                        , %(agency_name)s
                        , %(addresses)s
                        , %(contact)s
                    );
                    """,
                    {
                        "agency_uid": agency_uid,
                        **jsonize(agency),
                    },
                )
            # NOTE the partner_agency table is left for runtime (AddIfNotFound=True)

            # carriers
            with open(Path(__file__).with_name("carriers.json"), "r") as f:
                carriers = json.load(f)
            for carrier_name, carrier_info in carriers.items():
                carrier_uid = f"car_{KsuidMs()}"
                add_canonical(carrier_info)
                cur.execute(
                    """
                    insert into reference.carrier (carrier_uid, carrier_name, carrier_address)
                    values (%(carrier_uid)s, %(carrier_name)s, %(carrier_address)s);
                    """,
                    {
                        "carrier_uid": carrier_uid,
                        "carrier_name": carrier_name,
                        "carrier_address": json.dumps(carrier_info.get("address")),
                    },
                )
                for partner_name, partner_info in carrier_info["mapping"].items():
                    partner_uid = cur.execute(
                        "select partner_uid from reference.partner where partner_name = %(partner_name)s",
                        {"partner_name": partner_name},
                    ).fetchone()[0]
                    add_canonical(partner_info)
                    cur.execute(
                        """
                        insert into mapping.partner_carrier (
                              partner_uid
                            , carrier_uid
                            , carrier_name
                            , addresses
                            , contact
                            , carrier_creds
                        )
                        values (
                              %(partner_uid)s
                            , %(carrier_uid)s
                            , %(carrier_name)s
                            , %(addresses)s
                            , %(contact)s
                            , %(carrier_creds)s
                        );
                        """,
                        {
                            "partner_uid": partner_uid,
                            "carrier_uid": carrier_uid,
                            **jsonize(partner_info),
                        },
                    )

            # intermediaries: literally the same code with that word and car_ swapped out
            with open(Path(__file__).with_name("intermediaries.json"), "r") as f:
                intermediaries = json.load(f)
            for intermediary_name, intermediary_info in intermediaries.items():
                intermediary_uid = f"int_{KsuidMs()}"
                add_canonical(intermediary_info)
                cur.execute(
                    """
                    insert into reference.intermediary (intermediary_uid, intermediary_name, intermediary_address)
                    values (%(intermediary_uid)s, %(intermediary_name)s, %(intermediary_address)s);
                    """,
                    {
                        "intermediary_uid": intermediary_uid,
                        "intermediary_name": intermediary_name,
                        "intermediary_address": json.dumps(
                            intermediary_info.get("address")
                        ),
                    },
                )
                for partner_name, partner_info in intermediary_info["mapping"].items():
                    partner_uid = cur.execute(
                        "select partner_uid from reference.partner where partner_name = %(partner_name)s",
                        {"partner_name": partner_name},
                    ).fetchone()[0]
                    add_canonical(partner_info)
                    cur.execute(
                        """
                        insert into mapping.partner_intermediary (
                              partner_uid
                            , intermediary_uid
                            , intermediary_name
                            , addresses
                            , contact
                            , intermediary_creds
                        )
                        values (
                              %(partner_uid)s
                            , %(intermediary_uid)s
                            , %(intermediary_name)s
                            , %(addresses)s
                            , %(contact)s
                            , %(intermediary_creds)s
                        );
                        """,
                        {
                            "partner_uid": partner_uid,
                            "intermediary_uid": intermediary_uid,
                            **jsonize(partner_info),
                        },
                    )

        conn.commit()
    pool.close()


def jsonize(d: dict) -> dict:
    response = {k: (json.dumps(v) if isinstance(v, dict) else v) for k, v in d.items()}
    if "contact" in response:
        return response
    response["contact"] = None
    return response


def add_canonical(d: dict):
    if "addresses" in d:
        # agency, partner_carrier, or partner_intermediary
        for k in d["addresses"]:
            d["addresses"][k]["canonical"] = normalize_address(**d["addresses"][k])
    elif "address" in d:
        # carrier, intermediary
        d["address"]["canonical"] = normalize_address(**d["address"])
    return d


def normalize_address(
    address1: str, city: str, state: str, address2: Optional[str] = None, **kwargs
) -> str:
    one_liner = (
        f"{address1}, "
        + ("" if address2 is None else f"{address2}, ")
        + f"{city}, {state_names[state]}"
    )
    return expand_address(one_liner)[0]


# copy-pasted from app/util/address.py
state_names = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "AS": "American Samoa",  # TODO: supported?
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "GU": "Guam",  # TODO: supported?
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "MP": "Northern Mariana Islands",  # TODO: supported?
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "PR": "Puerto Rico",  # TODO: supported?
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "TT": "Trust Territories",  # TODO: supported?
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "VI": "Virgin Islands",  # TODO: supported?
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}

if __name__ == "__main__":
    main()
