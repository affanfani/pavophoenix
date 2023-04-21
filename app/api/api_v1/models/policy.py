from datetime import date
import decimal
from typing import Literal, Optional
from app.api.api_v1.models.application import CarrierRequestDTO
from app.api.api_v1.models.intermediary import Intermediary
from app.utils.io import PavoBase
from app.utils.models import PolicyLevelFee, RequestCarrier


class Policy(PavoBase):
    # new policies are only created by POSTs to the /application endpoint
    # for NewPolicy, application_uid and has_ga are set there
    # for PatchPolicy, they're set via a database call
    carrierSameAsApplication: Optional[bool]
    # carrier is added in subclasses
    policyNumber: Optional[str] = "TBD"
    lob: Optional[str]
    intermediariesSameAsApplication: Optional[bool]
    # intermediaries are added in subclasses
    inceptionDate: Optional[date]
    expirationDate: Optional[date]
    policyTerm: Optional[int]  # usually 12, but required
    policyTermUnit: Optional[Literal["days", "months", "years"]] = "months"
    premium: Optional[decimal.Decimal]
    # fees are added in subclasses
    minimumEarnedPercent: Optional[decimal.Decimal]
    daysToCancel: Optional[int]
    hasShortRateTerms: Optional[bool]
    hasFilings: Optional[bool]
    customGuid: Optional[str]
    # TODO could do _defaults as a class attribute,
    # as long as it's not added to .json() and .dict()
    defaults: Optional[dict]
    application_uid: Optional[str]
    has_ga: Optional[bool]
    lob_uid: Optional[str]
    pleaseVerify: Optional[list[str]]
    lob: str
    inceptionDate: date
    expirationDate: date
    policyTerm: int
    premium: decimal.Decimal
    # 3 fields added
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[Intermediary]]
    fees: Optional[list[PolicyLevelFee]]

    uid: Optional[str]


# class Policy(PavoBase):
#     lob: str
#     inceptionDate: date
#     expirationDate: date
#     policyTerm: int
#     premium: decimal.Decimal
#     # 3 fields added
#     carrier: Optional[CarrierRequestDTO]
#     intermediaries: Optional[list[Intermediary]]
#     fees: Optional[list[PolicyLevelFee]]
#     id: Optional[str]


class BasePolicy(PavoBase):
    # new policies are only created by POSTs to the /application endpoint
    # for NewPolicy, application_uid and has_ga are set there
    # for PatchPolicy, they're set via a database call
    carrierSameAsApplication: Optional[bool]
    # carrier is added in subclasses
    policyNumber: Optional[str] = "TBD"
    lob: Optional[str]
    intermediariesSameAsApplication: Optional[bool]
    # intermediaries are added in subclasses
    inceptionDate: Optional[date]
    expirationDate: Optional[date]
    policyTerm: Optional[int]  # usually 12, but required
    policyTermUnit: Optional[Literal["days", "months", "years"]] = "months"
    premium: Optional[decimal.Decimal]
    # fees are added in subclasses
    minimumEarnedPercent: Optional[decimal.Decimal]
    daysToCancel: Optional[int]
    hasShortRateTerms: Optional[bool]
    hasFilings: Optional[bool]
    customGuid: Optional[str]
    # TODO could do _defaults as a class attribute,
    # as long as it's not added to .json() and .dict()
    defaults: Optional[dict] = PrivateAttr()
    application_uid: Optional[str] = PrivateAttr()
    has_ga: Optional[bool] = PrivateAttr()
    lob_uid: Optional[str] = PrivateAttr()
    pleaseVerify: Optional[list[str]] = PrivateAttr()

    def __init__(self, **data):
        # fields required for a verified quote, along with their defaults
        self._defaults = {
            "minimumEarnedPercent": 0,
            "daysToCancel": 10,
            "hasShortRateTerms": False,
            "hasFilings": False,
        }
        super().__init__(**data)
        for field in ["application_uid", "lob_uid", "has_ga"]:
            if field in data:
                setattr(self, f"_{field}", data[field])
            else:
                setattr(self, f"_{field}", None)
        if self.lob and not self.lob_uid:
            with db.pool.connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    properties = cur.execute(
                        "select * from reference.lob where lob_name = %(lob_name)s",
                        {"lob_name": self.lob},
                    ).fetchone()
                    if not properties:
                        raise ValueError(f"{self.lob} not in list of known LOBs")
                    self._lob_uid = properties.get("lob_uid")
        return

    @property
    def defaults(self):
        return self._defaults

    @property
    def application_uid(self):
        return self._application_uid

    @property
    def has_ga(self):
        return self._has_ga

    @property
    def lob_uid(self):
        return self._lob_uid

    @property
    def pleaseVerify(self):
        return self._pleaseVerify


class NewPolicy(BasePolicy):
    # new policies are only created by POSTs to the /application endpoint
    # application_uid and (if applicable) ga are set there
    # 5 fields from BasePolicy are required for new policies
    lob: str
    inceptionDate: date
    expirationDate: date
    policyTerm: int
    premium: decimal.Decimal
    # 3 fields added
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    fees: Optional[list[PolicyLevelFee]]
    _uid: Optional[str] = PrivateAttr()

    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)

        # any fields required for a verified quote,
        # default them and note that they're needed
        self._uid = f"pol_{KsuidMs()}"
        please_verify = []
        for k, v in self.defaults.items():
            if getattr(self, k) is None:
                please_verify.append(k)
                setattr(self, k, v)

        if self.carrierSameAsApplication:
            # if same as application, ignore on the policy level
            # also, we will check in NewApplication that it's set there
            self.carrier = None
        elif not self.carrier:
            raise ValueError(
                "carrier must be set at a policy level "
                "if not the same as the rest of the application"
            )

        if self.intermediariesSameAsApplication:
            # if same as application, ignore on the policy level
            self.intermediaries = None
        elif self.intermediaries:
            # check that there are not too many intermediaries
            max_intermediaries = 1 if self.has_ga else 2
            if len(self.intermediaries) > max_intermediaries:
                raise ValueError(
                    "policy cannot list more than 2 intermedaries, "
                    "or 1 if the agency connects to Pavo through a GA"
                )

            # add intermediaries to the database
            for intermediary in self.intermediaries:
                cur.execute(
                    """
                    insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
                    values (%(uid)s, %(intermediary_uid)s, %(placement)s);
                    """,
                    {
                        "uid": self.uid,
                        "intermediary_uid": intermediary.uid,
                        "placement": intermediary.placement,
                    },
                )

        self._pleaseVerify = please_verify if len(please_verify) else None
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # intermediaries are left for application __init__
                # application __init__ also checks that carrier is set somewhere, if left out here
                cur.execute(
                    """
                    insert into funnel.policy (
                          policy_uid
                        , application_uid
                        , carrier_same_as_application
                        , carrier_uid
                        , policy_number
                        , lob_uid
                        , intermediaries_same_as_application
                        , inception_date
                        , expiration_date
                        , policy_term
                        , policy_term_unit
                        , premium
                        , fees
                        , minimum_earned_percent
                        , days_to_cancel
                        , has_short_rate_terms
                        , has_filings
                        , custom_guid
                        , please_verify
                    )
                    values (
                          %(uid)s
                        , %(application_uid)s
                        , %(carrierSameAsApplication)s
                        , %(carrier_uid)s
                        , %(policyNumber)s
                        , %(lob_uid)s
                        , %(intermediariesSameAsApplication)s
                        , %(inceptionDate)s
                        , %(expirationDate)s
                        , %(policyTerm)s
                        , %(policyTermUnit)s
                        , %(premium)s
                        , %(fees)s
                        , %(minimumEarnedPercent)s
                        , %(daysToCancel)s
                        , %(hasShortRateTerms)s
                        , %(hasFilings)s
                        , %(customGuid)s
                        , %(pleaseVerify)s
                    );
                    """,
                    {
                        "uid": self.uid,
                        "application_uid": self.application_uid,
                        "carrier_uid": None if not self.carrier else self.carrier.uid,
                        "lob_uid": self.lob_uid,
                        "pleaseVerify": None
                        if not self.pleaseVerify
                        else json.dumps(self.pleaseVerify),
                        **dict(db.jsonize(self)),
                    },
                )

    @property
    def uid(self):
        return self._uid


class PatchPolicy(BasePolicy):
    uid: str
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    fees: Optional[list[PolicyLevelFee]]

    @validator("intermediaries")
    def intermediaries_numbered(cls, v):
        return validate_intermediary_numbering(v)

    @validator("fees")
    def no_duplicate_fee_types(cls, v):
        return validate_fee_types(v, level="policy")

    def __init__(self, **data):
        super().__init__(**data)
        skip_db = ["uid", "carrier", "intermediaries", "lob", "fees"]
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    # TODO test; SQL dialects can be squirrely about aliases and asterisks
                    """
                    select p.*
                        , (app.carrier_uid is not null) as application_has_carrier
                        , (ag.ga_uid is not null) as has_ga
                        , l.lob_name
                    from funnel.policy p
                        left join reference.lob l
                            on p.lob_uid = l.lob_uid
                        left join funnel.application app
                            on p.application_uid = app.application_uid
                        left join reference.agency ag
                            on app.agency_uid = ag.agency_uid
                    where policy_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"policy '{self.uid}' does not exist")

                # update any fields included
                # TODO currently handled as several UPDATE statements;
                # might one dynamic query be almost as easy, making all the updates at once?
                # would it be more performant?
                self._application_uid = existing_record["application_uid"]
                self._has_ga = existing_record["has_ga"]
                # NOTE I don't entirely understand how
                # but existing_record["please_verify"] is already a list, not a JSON string
                self._pleaseVerify = existing_record["please_verify"]
                something_new_verified = False
                # if carrier is same as application, leave it at the application level
                # only even check the carrier if carrierSameAsApplication is false or omitted
                if self.carrierSameAsApplication:
                    # carrier must be set at the application level
                    # NOTE no need to check existing_record["carrier_same_as_application"]
                    # b/c if that is true, we'd have already checked when it was set
                    if not existing_record["application_has_carrier"]:
                        raise ValueError(
                            "policy carrier is said to be same as application level, "
                            "but carrier is not set at the application level"
                        )

                    # if the carrier *is* set at the application level,
                    # remove it at the policy level
                    self.carrier = None
                    cur.execute(
                        """
                        update funnel.policy
                        set carrier_same_as_application = true
                            , carrier_uid = null
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    )
                elif self.carrier:
                    # if user is updating the carrier, change it in the DB
                    cur.execute(
                        """
                        update funnel.policy
                        set carrier_uid = %(carrier_uid)s
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "carrier_uid": self.carrier.uid},
                    )
                elif existing_record["carrier_uid"]:
                    # if there was a carrier set before, set it here as well
                    self.carrier = RequestCarrier(uid=existing_record["carrier_uid"])
                # with intermediaries, if it's "same as application" but the application doesn't have any,
                # that's actually fine
                if self.intermediariesSameAsApplication:
                    # intermediaries are ignored when same as application
                    self.intermediaries = None
                    # NOTE deleting leaves holes in the numbering, and I'm AOK with that
                    cur.execute(
                        """
                        -- update policy table
                        update funnel.policy
                        set intermediaries_same_as_application = true
                        where policy_uid = %(uid)s;
                        -- update policy-intermediary table
                        delete from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    )
                elif self.intermediaries:
                    max_intermediaries = 1 if self.has_ga else 2
                    if len(self.intermediaries) > max_intermediaries:
                        raise ValueError(
                            "policy cannot list more than 2 intermedaries, "
                            "or 1 if the agency connects to Pavo through a GA"
                        )

                    # NOTE that deleting and re-inserting leaves holes in the numbering, and I'm AOK with that
                    cur.execute(
                        """
                        delete from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "intermediary_uid": self.intermediary.uid},
                    )
                    for intermediary in self.intermediaries:
                        cur.execute(
                            """
                            insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
                            values (%(uid)s, %(intermediary_uid)s, %(placement)s);
                            """,
                            {
                                "uid": self.uid,
                                "intermediary_uid": intermediary.uid,
                                "placement": intermediary.placement,
                            },
                        )
                else:
                    existing_intermediaries = cur.execute(
                        """
                        select * from funnel.policy_intermediary
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid},
                    ).fetchall()
                    if len(existing_intermediaries) and not self.intermediaries:
                        self.intermediaries = [
                            RequestIntermediary(
                                uid=intermediary["intermediary_uid"],
                                placement=intermediary["placement"],
                            )
                            for intermediary in existing_intermediaries
                        ]
                if self.lob_uid:
                    cur.execute(
                        """
                        update funnel.policy
                        set lob_uid = %(lob_uid)s
                        where policy_uid = %(uid)s;
                        """,
                        {"uid": self.uid, "lob_uid": self.lob_uid},
                    )
                else:
                    self.lob = existing_record["lob_name"]
                    self._lob_uid = existing_record["lob_uid"]
                # TODO how does a caller say "oh I didn't mean to add fees; let me use a PATCH to set them to None"?
                # this question may go for other fields as well
                # there's also no way to unset one of the "defaulted" fields, and add it back to "pleaseVerify"
                # but I'm not aprticularly worried about that one at the moment.
                if self.fees:
                    cur.execute(
                        """
                        update funnel.policy
                        set fees = %(fees)s
                        where policy_uid = %(uid)s;
                        """,
                        {
                            "uid": self.uid,
                            "fees": "["
                            + ",".join([fee.json() for fee in self.fees])
                            + "]",
                        },
                    )
                elif existing_record["fees"]:
                    self.fees = [
                        # NOTE again surprised that it's already a list
                        # and not a JSON dump of a list
                        PolicyLevelFee(**fee)
                        for fee in existing_record["fees"]
                    ]
                for f in self.__fields__.keys():
                    if f in skip_db:
                        # skip it: irrelevant, or already set above
                        continue
                    v = getattr(self, f)
                    field = db.camel_to_snake(f)
                    if v is None:
                        # was not set in this patch; add it to the object and move on
                        setattr(self, f, existing_record[field])
                        continue
                    if f in self.defaults:
                        # was set in this patch and now no longer needs verification
                        self._pleaseVerify.remove(f)
                        something_new_verified = True
                    # was set in this patch; add it to the database
                    cur.execute(
                        sql.SQL(
                            """
                            update funnel.policy
                            set {field} = %(value)s
                            where policy_uid = %(uid)s;
                            """
                        ).format(field=sql.Identifier(field)),
                        {"uid": self.uid, "value": v},
                    )
                if something_new_verified:
                    if not len(self.pleaseVerify):
                        self._pleaseVerify = None
                    cur.execute(
                        """
                        update funnel.policy
                        set please_verify = %(pleaseVerify)s
                        where policy_uid = %(uid)s;
                        """,
                        {
                            "uid": self.uid,
                            "pleaseVerify": None
                            if not self.pleaseVerify
                            else json.dumps(self.pleaseVerify),
                        },
                    )
                    application_please_verify = (
                        cur.execute(
                            """
                            select please_verify
                            from funnel.application
                            where application_uid = %(application_uid)s;
                            """,
                            {"application_uid": self.application_uid},
                        ).fetchone()["please_verify"]
                        or {}
                    )
                    if not self.pleaseVerify:
                        application_please_verify.pop(f"/policy/{self.uid}", None)
                    else:
                        application_please_verify[
                            f"/policy/{self.uid}"
                        ] = self._pleaseVerify
                    cur.execute(
                        """
                        update funnel.application
                        set please_verify = %(application_please_verify)s
                        where application_uid = %(application_uid)s;
                        """,
                        {
                            "application_uid": self.application_uid,
                            "application_please_verify": None
                            if not len(application_please_verify)
                            else json.dumps(application_please_verify),
                        },
                    )
        return


class ResponsePolicy(BasePolicy):
    uid: str
    carrier: Optional[ResponseCarrier]
    intermediaries: Optional[list[ResponseIntermediary]]
    fees: Optional[list[PolicyLevelFee]]

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        d["application_uid"] = obj.application_uid
        d["lob_uid"] = obj.lob_uid
        d["pleaseVerify"] = obj.pleaseVerify
        # TODO are these next 2 sections necessary?
        # or does it automatically coerce it into the riight classes
        if obj.carrier:
            d["carrier"] = ResponseCarrier(**obj.carrier.dict())
        if obj.intermediaries:
            d["intermediaries"] = [
                ResponseIntermediary(**intermediary.dict())
                for intermediary in obj.intermediaries
            ]
        return cls(**d)
