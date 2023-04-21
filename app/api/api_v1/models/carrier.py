from app.utils.io import PavoBase
from pydantic import PrivateAttr
from app.utils import address


class Carrier(PavoBase):
    name: str
    naicCode: str
    address: address.Address
    id: str

    @property
    def uid(self):
        return self._uid


class RequestCarrier(PavoBase):
    """If UID is not supplied, name is required along with either NAIC code or address."""

    uid: Optional[str]
    name: Optional[str]
    naicCode: Optional[str]
    address: Optional[address.Address]

    def __init__(self, **data):
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # if UID, populate remaining fields from DB
                if self.uid:
                    properties = cur.execute(
                        "select * from reference.carrier where carrier_uid = %(carrier_uid)s",
                        {"carrier_uid": self.uid},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(f"carrier '{self.uid}' not found")
                    self.name = properties["carrier_name"]
                    self.naicCode = properties["naic_code"]
                    self.address = address.Address(**properties["carrier_address"])
                    return

                if (not self.name) or ((not self.naicCode) and (not self.address)):
                    raise ValueError(
                        "if not including a carrier UID, must include a name and either NAIC code or address."
                    )

                # if NAIC code, populate remaining fields from first match
                if self.naicCode:
                    properties = cur.execute(
                        """
                        select * from reference.carrier
                        where carrier_name = %(name)s
                            and naic_code = %(naicCode)s;
                        """,
                        {"name": self.name, "naicCode": self.naicCode},
                    ).fetchone()
                    if properties is None:
                        raise ValueError(
                            f"NAIC code '{self.naicCode}' not found for carrier '{self.name}'"
                        )

                    self.uid = properties["carrier_uid"]
                    self.address = address.Address(**properties["carrier_address"])
                    return

                # if address, populate remaining fields from database
                # currently must be an exact match on name and address (canonical form and first 5 of zip)
                # if multiple matches, uses first match returned
                # when a match is found, if any fields don't match what's in the DB they are overwritten
                # nothing new is written *to* the database
                # TODO LATER make this more forgiving, or just consider this flow
                properties = cur.execute(
                    """
                    select carrier_uid
                        , carrier_name
                        , naic_code
                        , carrier_address
                    from reference.carrier
                    where carrier_name = %(carrier_name)s
                        and left(carrier_address ->> 'zip', 5) = left(%(zip)s, 5)
                        and carrier_address ->> 'canonical' = %(canonical)s;
                    """,
                    {
                        "carrier_name": self.name,
                        "zip": self.address.zip,
                        "canonical": self.address.canonical,
                    },
                ).fetchone()
                if not properties:
                    raise ValueError(
                        "no carrier found"
                        f" with name '{self.name}'"
                        f" and address '{self.address.json(indent=4)}'"
                    )

                self.uid = properties["carrier_uid"]
                self.name = properties["carrier_name"]
                self.naicCode = properties["naic_code"]
                self.address = address.Address(**properties["carrier_address"])
        return


class ResponseCarrier(PavoBase):
    uid: str
    name: str
    naicCode: Optional[str]  # not making naicCode required for now
    address: address.Address

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)
