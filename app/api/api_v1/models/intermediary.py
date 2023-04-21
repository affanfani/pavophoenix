from typing import Optional
from app.utils.address import Address
from app.utils.io import PavoBase
from app.utils.models import Contact


class Intermediary(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    address: Optional[Address]
    contact: Optional[Contact]
    placement: Optional[int] = 1


class NewIntermediary(PavoBase):
    """Intermediaries are any entities that stand between the carrier and the retail agent:
    MGA, wholesaler, non-retail broker, etc."""

    name: str
    address: address.Address
    contact: ReachableContact
    _uid: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # check for pre-existing exact match before inserting a new record
                # NOTE we do *not* check the contact info
                # we also don't have a PATCH for that; they just have to contact us
                existing_record = cur.execute(
                    """
                    select intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    from reference.intermediary
                    where intermediary_name = %(intermediary_name)s
                        and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and intermediary_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "intermediary_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if existing_record:
                    # if one exists, return the existing record silently
                    # this is not a security risk; it's not a user, just a third party
                    self._uid = existing_record["intermediary_uid"]
                    self.name = existing_record["intermediary_name"]
                    self.address = address.Address(
                        **existing_record["intermediary_address"]
                    )
                    self.contact = existing_record["contact"]
                    return

                self._uid = f"int_{KsuidMs()}"
                cur.execute(
                    """
                    insert into reference.intermediary (
                          intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    )
                    values (%(uid)s, %(name)s, %(address)s, %(contact)s);
                    """,
                    {"uid": self.uid, **dict(db.jsonize(self))},
                )
        return

    @property
    def uid(self):
        return self._uid


class RequestIntermediary(PavoBase):
    """If UID is not supplied, name and address are required."""

    uid: Optional[str]
    name: Optional[str]
    address: Optional[address.Address]
    contact: Optional[Contact]
    placement: Optional[int] = 1  # numbering starts from the agent

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, populate remaining fields from DB
                if self.uid:
                    properties = cur.execute(
                        "select * from reference.intermediary where intermediary_uid = %(intermediary_uid)s",
                        {"intermediary_uid": self.uid},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(f"intermediary '{self.uid}' not found")

                    self.name = properties["intermediary_name"]
                    self.address = address.Address(**properties["intermediary_address"])
                    self.contact = properties["contact"]
                    return

                # if no UID, populate all fields from name and address
                # currently must be an exact match on name and address (canonical form and first 5 of zip)
                # if multiple matches, uses first match returned
                # when a match is found, if any fields don't match what's in the DB they are overwritten
                # nothing new is written *to* the database
                # TODO LATER make this more forgiving, or just consider this flow
                properties = cur.execute(
                    """
                    select intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    from reference.intermediary
                    where intermediary_name = %(intermediary_name)s
                        and left(intermediary_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and intermediary_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "intermediary_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if not properties:
                    raise ValueError(
                        "no intermediary or general agency found"
                        f" with name '{self.name}'"
                        f" and address '{self.address.json(indent=4)}'"
                    )

                self.uid = properties["intermediary_uid"]
                self.name = properties["intermediary_name"]
                self.address = address.Address(**properties["intermediary_address"])
                self.contact = properties["contact"]
        return


class ResponseIntermediary(PavoBase):
    uid: str
    name: str
    address: address.Address
    contact: Optional[Contact]
    placement: Optional[int]  # skip for POST responses (resource creation)

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)
