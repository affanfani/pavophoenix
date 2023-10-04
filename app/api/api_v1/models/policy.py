import decimal, json
from typing import Optional, Literal, Any, Union
from datetime import date

from pydantic import PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row

from app.utils import db
from ..db import lob as db_lob
from . import base, fee, carrier as carr, intermediary as inty


class BasePolicy(base.PavoBase):
    # policy and application UIDs added in subclasses
    carrier_same_as_application: Optional[bool]
    # carrier added in subclasses
    policy_number: Optional[str]
    lob: Optional[str]
    intermediaries_same_as_application: Optional[bool]
    # intermediaries added in subclasses
    inception_date: Optional[date]
    expiration_date: Optional[date]
    policy_term: Optional[int]
    policy_term_unit: Optional[Literal["days", "months", "years"]]
    premium: Optional[decimal.Decimal]
    # fees added in subclasses
    minimum_earned_percent: Optional[decimal.Decimal]
    days_to_cancel: Optional[int]
    has_short_rate_terms: Optional[bool]
    has_filings: Optional[bool]
    custom_guid: Optional[str]


class NewPolicyDTO(BasePolicy, base.DTO):
    carrier_same_as_application: Optional[bool] = Field(
        alias="carrierSameAsApplication"
    )
    carrier: Optional[carr.CarrierRequestDTO]
    policy_number: Optional[str] = Field(alias="policyNumber", default="TBD")
    lob: str
    intermediaries_same_as_application: Optional[bool] = Field(
        alias="intermediariesSameAsApplication"
    )
    intermediaries: Optional[list[inty.NumberedIntermediaryRequestDTO]]
    inception_date: date
    expiration_date: date
    policy_term: int  # usually 12, but required
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit", default="months"
    )
    premium: decimal.Decimal
    fees: Optional[list[fee.PolicyLevelFeeRequestDTO]]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int]
    has_short_rate_terms: Optional[bool]
    has_filings: Optional[bool]
    custom_guid: Optional[str]

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if self.carrier_same_as_application:
            # ignored if same as application
            self.carrier = None
        elif not self.carrier:
            raise ValueError(
                "if `carrier_same_as_application` is not True, "
                "you have to specify a carrier for the policy."
            )
        if self.intermediaries_same_as_application:
            # ignored if same as application
            self.intermediaries = None
        return


class PolicyResponseDTO(BasePolicy, base.DTO):
    # same as NewPolicyDTO, but add UID and make everything optional
    # this allows us to reuse the field definitions in PatchPolicyDTO
    uid: Optional[str]
    carrier_same_as_application: Optional[bool] = Field(
        alias="carrierSameAsApplication"
    )
    carrier: Optional[carr.CarrierResponseDTO]
    policy_number: Optional[str]
    lob: Optional[str]
    intermediaries_same_as_application: Optional[bool] = Field(
        alias="intermediariesSameAsApplication"
    )
    intermediaries: Optional[list[inty.IntermediaryResponseDTO]]
    inception_date: Optional[date]
    expiration_date: Optional[date]
    policy_term: Optional[int]
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit"
    )
    premium: Optional[decimal.Decimal]
    fees: Optional[list[fee.PolicyLevelFeeResponseDTO]]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int]
    has_short_rate_terms: Optional[bool]
    has_filings: Optional[bool]
    custom_guid: Optional[str]


class PatchPolicyDTO(PolicyResponseDTO):
    # same as PolicyResponseDTO but add defaults and validation
    # hence the otherwise unexpected order in the code
    policy_number: Optional[str] = Field(alias="policyNumber", default="TBD")
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit", default="months"
    )

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if self.carrier_same_as_application:
            # ignored if same as application
            self.carrier = None
        if self.intermediaries_same_as_application:
            # ignored if same as application
            self.intermediaries = None
        return

    def add_uid(self, uid: str):
        self.uid = uid
        return

    @property
    def is_only_policy_number(self):
        d = self.dict()
        return set(d) == {"policy_number"} or set(d) == {"policy_number", "uid"}


class Policy(BasePolicy):
    # fields not included in BasePolicy:
    uid: Optional[str]
    application_uid: Optional[str]
    carrier: Optional[carr.Carrier]
    intermediaries: Optional[list[inty.NumberedIntermediary]]
    fees: Optional[list[fee.PolicyLevelFee]]
    lob_uid: Optional[str]
    _parent: Optional[Any] = PrivateAttr()
    _new: bool = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def to_dto(self) -> PolicyResponseDTO:
        """Create a response DTO out of this object."""
        d = self.dict()
        if self.carrier:
            d["carrier"] = self.carrier.to_dto()
        if self.intermediaries:
            d["intermediaries"] = [
                intermediary.to_dto() for intermediary in self.intermediaries
            ]
        return PolicyResponseDTO(**d)

    @classmethod
    async def from_dto(cls, obj: Union[NewPolicyDTO, PatchPolicyDTO]):
        """
        Create a Policy object from a request DTO.
        Does not set `_parent`.
        """
        if isinstance(obj, NewPolicyDTO):
            # populate a dictionary and create the object
            d = dict(obj)
            d["uid"] = f"pol_{KsuidMs()}"
            if obj.carrier:
                d["carrier"] = await carr.Carrier.from_dto(obj.carrier)
            if obj.intermediaries:
                d["intermediaries"] = [
                    await inty.NumberedIntermediary.from_dto(this)
                    for this in obj.intermediaries
                ]
            if obj.lob:
                d["lob_uid"] = await db_lob.ensure_existing_lob_and_retrieve_uid(
                    obj.lob
                )
            if obj.fees:
                d["fees"] = [fee.PolicyLevelFee(**this.dict()) for this in obj.fees]
            this = cls(**d)

            # tell all the children about their parent
            if this.carrier:
                this.carrier._parent = this
            if this.intermediaries:
                for intermediary in this.intermediaries:
                    intermediary._parent = this
            this._new = True
            this._synced_with_db = False
        else:
            assert isinstance(obj, PatchPolicyDTO), "policy DTO should be POST or PATCH"
            assert obj.uid is not None, "must add uid before creating a Policy object"

            # populate a dictionary and create the object
            d = {k: v for k, v in dict(obj).items() if v is not None}
            if obj.carrier:
                d["carrier"] = await carr.Carrier.from_dto(obj.carrier)
            if obj.intermediaries:
                d["intermediaries"] = [
                    inty.NumberedIntermediary.from_dto(this)
                    for this in obj.intermediaries
                ]
            if obj.lob:
                d["lob_uid"] = await db_lob.ensure_existing_lob_and_retrieve_uid(
                    obj.lob
                )
            if obj.fees:
                d["fees"] = [fee.PolicyLevelFee(this) for this in obj.fees]
            this = cls(**d)

            # tell all the children about their parent
            if this.carrier:
                this.carrier._parent = this
            if this.intermediaries:
                for intermediary in this.intermediaries:
                    intermediary._parent = this
            this._new = False
            this._synced_with_db = False
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        this = cls(uid=uid)
        this_record = await this.get_record()
        await this.update_from_record(this_record)
        this._new = False
        this._synced_with_db = True
        return this

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new policy.
        """
        record = self.to_record()
        record.pop("lob_name", None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "funnel", "policy")
        # Print query nicely
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        # if self.carrier:
        #     await self.carrier.save_to_db()
        if self.intermediaries:
            for this in self.intermediaries:
                await this.save_to_db()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(
        self, update_intermediaries_list: bool = True, unrefresh_quotes: bool = True
    ):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch policy.
        If the client is patching a policy, all the quotes are now no longer refreshed.
        """
        # TODO BENJAMIN CODE SMELL: notice that this method chains in the unrefreshing of the quotes.
        # should that be chained into the same method?
        # or should it be left separate, orthogonal, and included in the top-line code from say endpoints/policy.py?
        # (this is a general consideration, not just for this method.)
        # that way we always know where that code lives, it's not just buried deep within some chain somewhere,
        # and the code can read more like simple English.
        # on the other hand, the tradeoff is that you might forget to include it.
        # but that's what docstrings are for I think: remind the coder to include that afterward.
        # *maybe* I'm wrong... it does wig me out to think someone could forget to unrefresh the quotes.
        # but what I like is the idea of it being more readable and discoverable.
        record = self.to_record()
        record.pop("lob_name", None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "policy_uid", "funnel", "policy")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        if update_intermediaries_list:
            await inty.delete_numbered_intermediaries(self.uid, "Policy")
            if self.intermediaries:
                for this in self.intermediaries:
                    this.update_db()

        # tell all the children about their parent
        # TODO BENJAMIN why am I doing this here?
        # we are writing to the database, not reading from it to create new objects
        if self.carrier:
            self.carrier._parent = self
        if self.intermediaries:
            for intermediary in self.intermediaries:
                intermediary._parent = self

        # your quotes are no longer good here
        if unrefresh_quotes:
            await self.unrefresh_related_quotes()

        self._new = False
        self._synced_with_db = True
        return

    async def update_policy_quote_defaults(self):
        """
        If this policy includes anything that was set by default for some of the quotes,
        tell those policy_quote objects that those fields are no longer defaults but real values.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select *
                    from funnel.policy_quote
                    where policy_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                )
                policy_quotes = await cursor.fetchall()
                for policy_quote in policy_quotes:
                    defaulted, changed = policy_quote["defaulted"], False
                    if isinstance(defaulted, dict):
                        defaulted_keys = list(defaulted.keys())
                        for k in defaulted_keys:
                            if k in record:
                                defaulted.pop(k)
                                changed = True
                        if changed:
                            await cursor.execute(
                                """
                                update funnel.policy_quote
                                set defaulted = %(defaulted)s
                                where policy_quote_id = %(id)s
                                returning *;
                                """,
                                {
                                    "id": policy_quote["policy_quote_id"],
                                    "defaulted": None
                                    if not len(defaulted)
                                    else json.dumps(defaulted, cls=base.FixJSON),
                                },
                            )
                await connection.commit()
        return

    async def unrefresh_related_quotes(self):
        # NOTE for fear of circularity, I'm adapting this from application.py
        # rather than trying to import that module
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    update funnel.quote
                    set refreshed = False
                    where application_uid in (
                        select application_uid
                        from funnel.policy
                        where policy_uid = %(uid)s
                    );
                    """,
                    {"uid": self.uid},
                )
                await connection.commit()

    @classmethod
    async def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Policy object.
        Does not set either `_new` or `_synced_with_db`;
        technically we can't know either of these from a detached record.
        self.get_record() will also include application_uid and lob_uid;
        if your dictionary includes that, Policy.from_record() will add it to the object.
        """
        translations = {"policy_uid": "uid", "lob_name": "lob"}
        d = {translations.get(k, k): v for k, v in record.items()}
        carrier_uid = d.pop("carrier_uid")
        if carrier_uid:
            d["carrier"] = await carr.Carrier.from_uid(carrier_uid)
        this = cls(**d)
        intermediary_records = await inty.get_numbered_records(
            record["application_uid"], level="Policy"
        )
        if len(intermediary_records):
            this.intermediaries = [
                await inty.NumberedIntermediary.from_record(
                    intermediary_record, level="Policy"
                )
                for intermediary_record in intermediary_records
            ]

        # tell all the children about their parent
        if this.carrier:
            this.carrier._parent = this
        if this.intermediaries:
            for intermediary in this.intermediaries:
                intermediary._parent = this
        this._new = None
        this._synced_with_db = None
        return this

    async def update_from_db(self):
        record = await self.get_record()
        if record:
            await self.update_from_record(record)
        self._new = False
        self._synced_with_db = True
        return

    async def update_from_record(self, record: dict):
        """
        If you have an Policy object, and a dictionary shaped like a database record,
        use this to udpate your Policy object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        self.get_record() will also include application_uid and lob_uid;
        if your dictionary includes that, self.update_from_record() will add it to the object.
        """
        translations = {"policy_uid": "uid", "lob_name": "lob"}
        d = {translations.get(k, k): v for k, v in record.items()}
        carrier_uid = d.pop("carrier_uid")
        if carrier_uid:
            d["carrier"] = await carr.Carrier.from_uid(carrier_uid)
        if d.get("fees", None):
            d["fees"] = [fee.PolicyLevelFee(**this) for this in d["fees"]]
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)

        self.intermediaries = None
        intermediary_records = await inty.get_numbered_records(
            record["application_uid"], level="Policy"
        )
        if len(intermediary_records):
            self.intermediaries = [
                await inty.NumberedIntermediary.from_record(
                    intermediary_record, level="Policy"
                )
                for intermediary_record in intermediary_records
            ]

        # tell all the children about their parent
        if self.carrier:
            self.carrier._parent = self
        if self.intermediaries:
            for intermediary in self.intermediaries:
                intermediary._parent = self
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                if self.new:
                    # NOTE!! we are very explicit here that, unlike with some other classes
                    # we do not currently and do not plan to do any fuzzy matching with policies
                    # it's just too fraught with difficulty
                    # we do include a custom_guid field for that reason. "feel free to send your own!"
                    if not self.custom_guid:
                        return None

                    await cursor.execute(
                        """
                        select p.*, l.lob_name
                        from funnel.policy p
                            left join reference.lob l
                                on p.lob_uid = l.lob_uid
                        where p.custom_guid = %(custom_guid)s
                        """,
                        {"custom_guid": self.custom_guid},
                    )
                    return await cursor.fetchone()

                await cursor.execute(
                    """
                    select p.*, l.lob_name
                    from funnel.policy p
                        left join reference.lob l
                            on p.lob_uid = l.lob_uid
                    where policy_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = dict(self)
        for k, v in {"policy_uid": "uid", "lob_name": "lob"}.items():
            record[k] = record.pop(v)
        if record["carrier"] is not None:
            record["carrier_uid"] = record.pop("carrier").uid
        else:
            # Handle the case where the carrier is None
            record["carrier_uid"] = None
            record.pop("carrier", None)
        record.pop("intermediaries", None)
        record["fees"] = fee.fees_to_record(record["fees"])
        return record

    def get_intermediary(self, placement: int) -> Optional[inty.NumberedIntermediary]:
        if not self.intermediaries:
            return None
        these = {this.placement: this.intermediary for this in self.intermediaries}
        return these[placement]

    def get_fee(self, fee_type: fee.PolicyLevelFeeType):
        if not self.fees:
            return None
        for each_fee in self.fees:
            if each_fee.type == fee_type:
                return each_fee.amount
        return None

    @property
    def parent(self):
        if not hasattr(self, "_parent"):
            return None
        return self._parent

    @property
    def new(self):
        if not hasattr(self, "_new"):
            return None
        return self._new


async def get_policy_uids_from_application_uid(
    application_uid: str,
) -> list[dict[str, Any]]:
    """
    Get all the policy UIDs in the database associated with this application UID.
    If none exist, returns an empty list.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select pol.policy_uid
                from funnel.policy pol
                where pol.application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            policies = await cursor.fetchall()
            return [policy["policy_uid"] for policy in policies]


async def get_policy_records(application_uid: str) -> list[dict[str, Any]]:
    """
    Get all the policy records in the database associated with this application.
    If none exist, returns an empty list.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                "select * from funnel.policy where application_uid = %(application_uid)s;",
                {"application_uid": application_uid},
            )
            return await cursor.fetchall()


async def update_policy_number(policy_uid: str, policy_number: str):
    """
    Update just the policy number on an existing policy in the database.
    Implementing this as a separate function to keep things slim.
    Implementing it as a separate *endpoint* to capture the intent of the user.
    This does not in any case affect or invalidate the quotes on the application,
    the way other changes to the policy do.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                "update funnel.policy set policy_number = %(policy_number)s where policy_uid = %(policy_uid)s;",
                {"policy_uid": policy_uid, "policy_number": policy_number},
            )
            await cursor.commit()
    return


# TODO SOON database logic for DELETE method on /policy endpoint


# from datetime import date
# import decimal
# from typing import Literal, Optional
#
# from pydantic import PrivateAttr
# from app.api.api_v1.db.lob import ensure_existing_lob_and_retrieve_uid
# from . import base

# from datetime import date
# import decimal
# from typing import Literal, Optional

# from pydantic import PrivateAttr
# from app.api.api_v1.db.lob import ensure_existing_lob_and_retrieve_uid
# from app.api.api_v1.models.application import CarrierRequestDTO
# from app.api.api_v1.models.intermediary import Intermediary
# from app.utils.io import PavoBase
# from app.utils.models import (
#     PolicyLevelFee,
#     RequestCarrier,
#     RequestIntermediary,
#     ResponseCarrier,
#     ResponseIntermediary,
# )


# class Policy(base.PavoBase):
#     # new policies are only created by POSTs to the /application endpoint
#     # for NewPolicy, application_uid and has_ga are set there
#     # for PatchPolicy, they're set via a database call
#     carrierSameAsApplication: Optional[bool]
#     # carrier is added in subclasses
#     policyNumber: Optional[str] = "TBD"
#     lob: Optional[str]
#     intermediariesSameAsApplication: Optional[bool]
#     # intermediaries are added in subclasses
#     inceptionDate: Optional[date]
#     expirationDate: Optional[date]
#     policyTerm: Optional[int]  # usually 12, but required
#     policyTermUnit: Optional[Literal["days", "months", "years"]] = "months"
#     premium: Optional[decimal.Decimal]
#     # fees are added in subclasses
#     minimumEarnedPercent: Optional[decimal.Decimal]
#     daysToCancel: Optional[int]
#     hasShortRateTerms: Optional[bool]
#     hasFilings: Optional[bool]
#     customGUID: Optional[str]
#     # TODO could do _defaults as a class attribute,
#     # as long as it's not added to .json() and .dict()
#     defaults: Optional[dict]
#     application_uid: Optional[str]
#     has_ga: Optional[bool]
#     lob_uid: Optional[str]
#     pleaseVerify: Optional[list[str]]
#     lob: str
#     inceptionDate: date
#     expirationDate: date
#     policyTerm: int
#     premium: decimal.Decimal
#     # 3 fields added
#     carrier: Optional[CarrierRequestDTO]
#     intermediaries: Optional[list[Intermediary]]
#     fees: Optional[list[PolicyLevelFee]]

#     uid: Optional[str]


#     # TODO could do _defaults as a class attribute,
#     # as long as it's not added to .json() and .dict()
#     _defaults: Optional[dict] = PrivateAttr()
#     _application_uid: Optional[str] = PrivateAttr()
#     _has_ga: Optional[bool] = PrivateAttr()
#     _lob_uid: Optional[str] = PrivateAttr()
#     _pleaseVerify: Optional[list[str]] = PrivateAttr()

#     def __init__(self, **data):
#         # fields required for a verified quote, along with their defaults
#         self._defaults = {
#             "minimumEarnedPercent": 0,
#             "daysToCancel": 10,
#             "hasShortRateTerms": False,
#             "hasFilings": False,
#         }
#         super().__init__(**data)
#         for field in ["application_uid", "lob_uid", "has_ga"]:
#             if field in data:
#                 setattr(self, f"_{field}", data[field])
#             else:
#                 setattr(self, f"_{field}", None)
#         if self.lob and not self.lob_uid:
#             lob_uid = ensure_existing_lob_and_retrieve_uid(self.lob)
#             self._lob_uid = lob_uid
#         return

#     @property
#     def defaults(self):
#         return self._defaults

#     @property
#     def application_uid(self):
#         return self._application_uid

#     @property
#     def has_ga(self):
#         return self._has_ga

#     @property
#     def lob_uid(self):
#         return self._lob_uid

#     @property
#     def pleaseVerify(self):
#         return self._pleaseVerify


# class NewPolicy(BasePolicy):
#     # new policies are only created by POSTs to the /application endpoint
#     # application_uid and (if applicable) ga are set there
#     # 5 fields from BasePolicy are required for new policies
#     lob: str
#     inceptionDate: date
#     expirationDate: date
#     policyTerm: int
#     premium: decimal.Decimal
#     # 3 fields added
#     carrier: Optional[RequestCarrier]
#     intermediaries: Optional[list[RequestIntermediary]]
#     fees: Optional[list[PolicyLevelFee]]
#     _uid: Optional[str] = PrivateAttr()

#     @validator("intermediaries")
#     def intermediaries_numbered(cls, v):
#         return validate_intermediary_numbering(v)

#     @validator("fees")
#     def no_duplicate_fee_types(cls, v):
#         return validate_fee_types(v, level="policy")

#     def __init__(self, **data):
#         super().__init__(**data)

#         # any fields required for a verified quote,
#         # default them and note that they're needed
#         self._uid = f"pol_{KsuidMs()}"
#         self.generate_please_verifies()
#         save_new_policy_to_db(self)

#     def generate_please_verifies(self):
#         please_verify = []
#         for k, v in self.defaults.items():
#             if getattr(self, k) is None:
#                 please_verify.append(k)
#                 setattr(self, k, v)
#         self._pleaseVerify = please_verify if len(please_verify) else None

#     @property
#     def uid(self):
#         return self._uid


# class PatchPolicy(BasePolicy):
#     uid: str
#     carrier: Optional[RequestCarrier]
#     intermediaries: Optional[list[RequestIntermediary]]
#     fees: Optional[list[PolicyLevelFee]]

#     @validator("intermediaries")
#     def intermediaries_numbered(cls, v):
#         return validate_intermediary_numbering(v)

#     @validator("fees")
#     def no_duplicate_fee_types(cls, v):
#         return validate_fee_types(v, level="policy")

#     def __init__(self, **data):
#         super().__init__(**data)
#         skip_db = ["uid", "carrier", "intermediaries", "lob", "fees"]
#         async with db.pool.connection() as conn:
#             async with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = await cur.execute(
#                     # TODO test; SQL dialects can be squirrely about aliases and asterisks
#                     """
#                     select p.*
#                         , (app.carrier_uid is not null) as application_has_carrier
#                         , (ag.ga_uid is not null) as has_ga
#                         , l.lob_name
#                     from funnel.policy p
#                         left join reference.lob l
#                             on p.lob_uid = l.lob_uid
#                         left join funnel.application app
#                             on p.application_uid = app.application_uid
#                         left join reference.agency ag
#                             on app.agency_uid = ag.agency_uid
#                     where policy_uid = %(uid)s;
#                     """,
#                     {"uid": self.uid},
#                 ).fetchone()
#                 if not existing_record:
#                     raise ValueError(f"policy '{self.uid}' does not exist")

#                 # update any fields included
#                 # TODO currently handled as several UPDATE statements;
#                 # might one dynamic query be almost as easy, making all the updates at once?
#                 # would it be more performant?
#                 self._application_uid = existing_record["application_uid"]
#                 self._has_ga = existing_record["has_ga"]
#                 # NOTE I don't entirely understand how
#                 # but existing_record["please_verify"] is already a list, not a JSON string
#                 self._pleaseVerify = existing_record["please_verify"]
#                 something_new_verified = False
#                 # if carrier is same as application, leave it at the application level
#                 # only even check the carrier if carrierSameAsApplication is false or omitted
#                 if self.carrierSameAsApplication:
#                     # carrier must be set at the application level
#                     # NOTE no need to check existing_record["carrier_same_as_application"]
#                     # b/c if that is true, we'd have already checked when it was set
#                     if not existing_record["application_has_carrier"]:
#                         raise ValueError(
#                             "policy carrier is said to be same as application level, "
#                             "but carrier is not set at the application level"
#                         )

#                     # if the carrier *is* set at the application level,
#                     # remove it at the policy level
#                     self.carrier = None
#                     await cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_same_as_application = true
#                             , carrier_uid = null
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     )
#                     await conn.commit()
#                 elif self.carrier:
#                     # if user is updating the carrier, change it in the DB
#                     await cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_uid = %(carrier_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "carrier_uid": self.carrier.uid},
#                     )
#                     await conn.commit()
#                 elif existing_record["carrier_uid"]:
#                     # if there was a carrier set before, set it here as well
#                     self.carrier = RequestCarrier(uid=existing_record["carrier_uid"])
#                 # with intermediaries, if it's "same as application" but the application doesn't have any,
#                 # that's actually fine
#                 if self.intermediariesSameAsApplication:
#                     # intermediaries are ignored when same as application
#                     self.intermediaries = None
#                     # NOTE deleting leaves holes in the numbering, and I'm AOK with that
#                     await cur.execute(
#                         """
#                         -- update policy table
#                         update funnel.policy
#                         set intermediaries_same_as_application = true
#                         where policy_uid = %(uid)s;
#                         -- update policy-intermediary table
#                         delete from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     )
#                     await conn.commit()
#                 elif self.intermediaries:
#                     max_intermediaries = 1 if self.has_ga else 2
#                     if len(self.intermediaries) > max_intermediaries:
#                         raise ValueError(
#                             "policy cannot list more than 2 intermedaries, "
#                             "or 1 if the agency connects to Pavo through a GA"
#                         )

#                     # NOTE that deleting and re-inserting leaves holes in the numbering, and I'm AOK with that
#                     await cur.execute(
#                         """
#                         delete from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "intermediary_uid": self.intermediary.uid},
#                     )
#                     await conn.commit()
#                     for intermediary in self.intermediaries:
#                         await cur.execute(
#                             """
#                             insert into funnel.policy_intermediary (policy_uid, intermediary_uid, placement)
#                             values (%(uid)s, %(intermediary_uid)s, %(placement)s);
#                             """,
#                             {
#                                 "uid": self.uid,
#                                 "intermediary_uid": intermediary.uid,
#                                 "placement": intermediary.placement,
#                             },
#                         )
#                       await conn.commit()
#                 else:
#                     existing_intermediaries = await cur.execute(
#                         """
#                         select * from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     ).fetchall()
#                     if len(existing_intermediaries) and not self.intermediaries:
#                         self.intermediaries = [
#                             RequestIntermediary(
#                                 uid=intermediary["intermediary_uid"],
#                                 placement=intermediary["placement"],
#                             )
#                             for intermediary in existing_intermediaries
#                         ]
#                 if self.lob_uid:
#                     await cur.execute(
#                         """
#                         update funnel.policy
#                         set lob_uid = %(lob_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "lob_uid": self.lob_uid},
#                     )
#                     await conn.commit()
#                 else:
#                     self.lob = existing_record["lob_name"]
#                     self._lob_uid = existing_record["lob_uid"]
#                 # TODO how does a caller say "oh I didn't mean to add fees; let me use a PATCH to set them to None"?
#                 # this question may go for other fields as well
#                 # there's also no way to unset one of the "defaulted" fields, and add it back to "pleaseVerify"
#                 # but I'm not aprticularly worried about that one at the moment.
#                 if self.fees:
#                     await cur.execute(
#                         """
#                         update funnel.policy
#                         set fees = %(fees)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {
#                             "uid": self.uid,
#                             "fees": "["
#                             + ",".join([fee.json() for fee in self.fees])
#                             + "]",
#                         },
#                     )
#                     await conn.commit()
#                 elif existing_record["fees"]:
#                     self.fees = [
#                         # NOTE again surprised that it's already a list
#                         # and not a JSON dump of a list
#                         PolicyLevelFee(**fee)
#                         for fee in existing_record["fees"]
#                     ]
#                 for f in self.__fields__.keys():
#                     if f in skip_db:
#                         # skip it: irrelevant, or already set above
#                         continue
#                     v = getattr(self, f)
#                     field = db.camel_to_snake(f)
#                     if v is None:
#                         # was not set in this patch; add it to the object and move on
#                         setattr(self, f, existing_record[field])
#                         continue
#                     if f in self.defaults:
#                         # was set in this patch and now no longer needs verification
#                         self._pleaseVerify.remove(f)
#                         something_new_verified = True
#                     # was set in this patch; add it to the database
#                     await cur.execute(
#                         sql.SQL(
#                             """
#                             update funnel.policy
#                             set {field} = %(value)s
#                             where policy_uid = %(uid)s;
#                             """
#                         ).format(field=sql.Identifier(field)),
#                         {"uid": self.uid, "value": v},
#                     )
#                     await conn.commit()
#                 if something_new_verified:
#                     if not len(self.pleaseVerify):
#                         self._pleaseVerify = None
#                     await cur.execute(
#                         """
#                         update funnel.policy
#                         set please_verify = %(pleaseVerify)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {
#                             "uid": self.uid,
#                             "pleaseVerify": None
#                             if not self.pleaseVerify
#                             else json.dumps(self.pleaseVerify),
#                         },
#                     )
#                     await conn.commit()
#                     application_please_verify = (
#                         await cur.execute(
#                             """
#                             select please_verify
#                             from funnel.application
#                             where application_uid = %(application_uid)s;
#                             """,
#                             {"application_uid": self.application_uid},
#                         ).fetchone()["please_verify"]
#                         or {}
#                     )
#                     if not self.pleaseVerify:
#                         application_please_verify.pop(f"/policy/{self.uid}", None)
#                     else:
#                         application_please_verify[
#                             f"/policy/{self.uid}"
#                         ] = self._pleaseVerify
#                     await cur.execute(
#                         """
#                         update funnel.application
#                         set please_verify = %(application_please_verify)s
#                         where application_uid = %(application_uid)s;
#                         """,
#                         {
#                             "application_uid": self.application_uid,
#                             "application_please_verify": None
#                             if not len(application_please_verify)
#                             else json.dumps(application_please_verify),
#                         },
#                     )
#                     await conn.commit()
#         return


# class ResponsePolicy(BasePolicy):
#     uid: str
#     carrier: Optional[ResponseCarrier]
#     intermediaries: Optional[list[ResponseIntermediary]]
#     fees: Optional[list[PolicyLevelFee]]

#     @classmethod
#     def create_response(cls, obj):
#         d = obj.dict()
#         d["uid"] = obj.uid
#         d["application_uid"] = obj.application_uid
#         d["lob_uid"] = obj.lob_uid
#         d["pleaseVerify"] = obj.pleaseVerify
#         # TODO are these next 2 sections necessary?
#         # or does it automatically coerce it into the riight classes
#         if obj.carrier:
#             d["carrier"] = ResponseCarrier(**obj.carrier.dict())
#         if obj.intermediaries:
#             d["intermediaries"] = [
#                 ResponseIntermediary(**intermediary.dict())
#                 for intermediary in obj.intermediaries
#             ]
#         return cls(**d)
