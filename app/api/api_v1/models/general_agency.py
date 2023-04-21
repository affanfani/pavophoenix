class BaseGeneralAgency(PavoBase):
    """A licensed entity with one or more agencies.
    Any of the GA's agencies can use Pavo; our primary relationship is with the GA itself.
    Be sure to add the agency via the `/agency` endpoint, and include yourself as the GA.
    """

    # all fields are required
    name: str
    address: address.Address
    contact: ReachableContact
    shortName: str

    @validator("shortName")
    def short_name_is_valid(cls, v):
        if not re.match(r"[a-z0-9_]{1,32}", v):
            raise ValueError(
                f"GA short name '{v}' must be at most 32 characters "
                "and made up of only lowercase letters, numbers, and underscores."
            )

        return v


class NewGeneralAgency(BaseGeneralAgency):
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
                    # if a record exists, check the contact information
                    new_contact, existing_contact = (
                        self.contact,
                        existing_record["contact"],
                    )
                    if existing_contact:
                        # if the existing contact is a full ReachableContact, adopt that
                        if all(
                            f in existing_contact for f in ["name", "phone", "email"]
                        ):
                            new_contact = ReachableContact(**existing_contact)
                        # otherwise, actually update the existing contact, as long as there are no conflicts
                        else:
                            conflicts = [
                                k
                                for k, v in existing_contact.items()
                                if v is not None and v != getattr(new_contact, k)
                            ]
                            if not len(conflicts):
                                cur.execute(
                                    """
                                    update reference.intermediary
                                    set contact = %(contact)s
                                    where intermediary_uid = %(intermediary_uid)s;
                                    """,
                                    {
                                        "intermediary_uid": existing_record[
                                            "intermediary_uid"
                                        ],
                                        "contact": self.contact.json(),
                                    },
                                )
                                # if there *are* conflicts, raise an error
                            else:
                                raise ValueError(
                                    f"contact given ({new_contact.json()}) "
                                    "conflicts with contact on file for that entity "
                                    f"(intermediary UID {existing_record['intermediary_uid']}, "
                                    f"contact {json.dumps(existing_contact)})\n"
                                    f"the following fields do not match: {json.dumps(conflicts)}"
                                )

                    # then check if a corresponding GA record already exists for the intermediary record
                    ga_record = cur.execute(
                        """
                        select * from reference.general_agency
                        where intermediary_uid = %(intermediary_uid)s;
                        """,
                        existing_record,
                    ).fetchone()
                    # if a GA record exists, return the existing record silently in test environments
                    # or fail in production; we do not want to return other GAs' UIDs
                    if ga_record:
                        if os.environ.get("PRODUCTION"):
                            raise ValueError(
                                f"general agency already exists: {self.json(indent=4)}"
                            )

                        self._uid = ga_record["ga_uid"]
                        self.name = existing_record["intermediary_name"]
                        self.address = address.Address(
                            **existing_record["intermediary_address"]
                        )
                        self.contact = new_contact
                        self.shortName = ga_record["short_name"]
                        return

                    # otherwise, add a GA record to go with the intermediary record
                    # and return the new record
                    # but check first that the shortname is unique
                    short_name_record = cur.execute(
                        """
                        select *
                        from reference.general_agency
                        where short_name = %(shortName)s;
                        """,
                        {"shortName": self.shortName},
                    ).fetchone()
                    if short_name_record:
                        raise ValueError(f"shortName '{self.shortName}' already in use")

                    self._uid = f"ga_{KsuidMs()}"
                    cur.execute(
                        """
                        insert into reference.general_agency (ga_uid, intermediary_uid, short_name)
                        values (%(uid)s, %(intermediary_uid)s, %(shortName)s);
                        """,
                        {
                            "uid": self.uid,
                            "intermediary_uid": existing_record["intermediary_uid"],
                            "shortName": self.shortName,
                        },
                    )
                    return

                # if no existing intermediary record, create that along with a corresponding GA record
                # and return the new record
                # but check first that the shortname is unique
                short_name_record = cur.execute(
                    """
                    select *
                    from reference.general_agency
                    where short_name = %(shortName)s;
                    """,
                    {"shortName": self.shortName},
                ).fetchone()
                if short_name_record:
                    raise ValueError(f"shortName '{self.shortName}' already in use")

                self._uid = f"ga_{KsuidMs()}"
                intermediary_uid = f"int_{KsuidMs()}"
                db_dict = {
                    "ga_uid": self.uid,
                    "intermediary_uid": intermediary_uid,
                    **dict(db.jsonize(self)),
                }
                cur.execute(
                    """
                    insert into reference.intermediary (
                          intermediary_uid
                        , intermediary_name
                        , intermediary_address
                        , contact
                    )
                    values (
                          %(intermediary_uid)s
                        , %(name)s
                        , %(address)s
                        , %(contact)s
                    );
                    """,
                    db_dict,
                )
                cur.execute(
                    """
                    insert into reference.general_agency (
                          ga_uid
                        , intermediary_uid
                        , short_name
                    )
                    values (
                          %(ga_uid)s
                        , %(intermediary_uid)s
                        , %(shortName)s
                    );
                    """,
                    db_dict,
                )
        return

    @property
    def uid(self):
        return self._uid


class ResponseGeneralAgency(PavoBase):
    uid: str
    name: str
    address: address.Address
    contact: Optional[Contact]
    shortName: str

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)


class PolicyLevelFee(PavoBase):
    type: PolicyLevelFeeType
    amount: Optional[decimal.Decimal] = 0
    _financed: bool = PrivateAttr()

    class Config:
        schema_extra = {
            "example": {
                "type": "Policy Fee",
                "amount": 20,
            }
        }

    @validator("amount")
    def amount_is_zero_or_positive(cls, v, values):
        if v is None:
            return 0

        if v < 0:
            raise ValueError(
                f"Fee amount ({v} for {values['type']}) cannot be less than zero."
            )

        return v

    def __init__(self, **data):
        super().__init__(**data)
        # _financed is currently set via overall rules
        # rules could vary by provider in the future, but we do not expect this
        self._financed = self.type == PolicyLevelFeeType.TAX_STAMP_FEE
        return

    @property
    def financed(self):
        return self._financed
