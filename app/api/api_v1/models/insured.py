from typing import Optional

from ksuid import KsuidMs
from app.api.api_v1.models.contact import ReachableContact
from app.utils import address
from app.utils.io import PavoBase


class Insured(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    dba: Optional[str]  # never required
    addresses: Optional[address.InsuredAddresses]
    contact: Optional[ReachableContact]


class BaseInsured(PavoBase):
    # if they have a UID, yay they use it
    # if not, they need all the rest minus dba (optional)
    uid: Optional[str]
    name: Optional[str]
    dba: Optional[str]  # never required
    addresses: Optional[address.InsuredAddresses]
    contact: Optional[ReachableContact]


class RequestInsured(BaseInsured):
    # name, addresses, and contact are all required if no UID,
    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, pull the record from the DB if it exists
                # and overrwrite any other values on the insured with what you find
                if self.uid:
                    existing_record = cur.execute(
                        """
                        select * from reference.insured
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    ).fetchone()
                    if not existing_record:
                        raise ValueError(f"insured '{self.uid}' does not exist")

                    self.name = existing_record["insured_name"]
                    self.dba = existing_record["dba"]
                    self.addresses = address.InsuredAddresses(
                        **existing_record["addresses"]
                    )
                    self.contact = ReachableContact(**existing_record["contact"])
                    return

                # if no UID, require name, addresses, and contact
                if (not self.name) or (not self.addresses) or (not self.contact):
                    raise ValueError(
                        "name, addresses, and contact are required for new insureds. "
                        "for existing insureds, supply the UID."
                    )

                # if all 3, check for an exact match in the DB (name, DBA, business + risk addresses)
                # reasoning: I really don't want to keep proliferating insured IDs if they forget to include it,
                # and in my estimation so far there's no harm in returning a UID (as with carriers and intermediaries)
                # we add risk address because otherwise if multiple applications were submitted for different risk addresses,
                # all but the first risk address would be written over.
                # NOTE this also means that technically an insured UID and record refer to an insured/risk address combo.
                # TODO! there could be a lot of rethinking here. what if an insured wants to bundle multiple policies from different risk addresses?
                existing_record = cur.execute(
                    """
                    select * from reference.insured
                    where insured_name = %(name)s
                        and dba = %(dba)s
                        and left(addresses #>> '{business, zip}', 5) = left(%(business_zip)s, 5)
                        and addresses #>> '{business, canonical}' = %(business_canonical)s
                        and left(addresses #>> '{risk, zip}', 5) = left(%(risk_zip)s, 5)
                        and addresses #>> '{risk, canonical}' = %(risk_canonical)s;
                    """,
                    {
                        "name": self.name,
                        "dba": self.dba,
                        "business_zip": self.addresses.business.zip,
                        "business_canonical": self.addresses.business.canonical,
                        "risk_zip": self.addresses.risk.zip,
                        "risk_canonical": self.addresses.risk.canonical,
                    },
                ).fetchone()
                if existing_record:
                    self.uid = existing_record["insured_uid"]
                    self.name = existing_record["insured_name"]
                    self.dba = existing_record["dba"]
                    self.addresses = address.InsuredAddresses(
                        existing_record["addresses"]
                    )
                    self.contact = ReachableContact(**existing_record["contact"])
                    return

                # if no match, generate a new UID and add a record to the DB
                self.uid = f"insd_{KsuidMs()}"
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
                    dict(db.jsonize(self)),
                )
        return


class PatchInsured(BaseInsured):
    uid: str

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    """
                    select insured_uid from reference.insured
                    where insured_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"insured '{self.uid}' does not exist")

                # update any fields included
                if self.name:
                    cur.execute(
                        """
                        update reference.insured
                        set insured_name = %(name)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "name": self.name},
                    )
                if self.dba:
                    cur.execute(
                        """
                        update reference.insured
                        set dba = %(dba)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "dba": self.dba},
                    )
                if self.addresses:
                    cur.execute(
                        """
                        update reference.insured
                        set addresses = %(addresses)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "addresses": self.addresses.json()},
                    )
                if self.contact:
                    cur.execute(
                        """
                        update reference.insured
                        set contact = %(contact)s
                        where insured_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "contact": self.contact.json()},
                    )
                # fill out remaining fields to return updated record
                updated_record = cur.execute(
                    """
                    select * from reference.insured
                    where insured_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                self.name = updated_record["insured_name"]
                self.dba = updated_record["dba"]
                self.addresses = address.InsuredAddresses(**updated_record["addresses"])
                self.contact = ReachableContact(**updated_record["contact"])
        return


class ResponseInsured(BaseInsured):
    # ResponseInsured is not technically needed; UID is already present, and not as a PrivateAttr.
    # (so we can just return a BaseInsured)
    # I maintain the Request/Response structure for parallelism
    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        return cls(**d)
