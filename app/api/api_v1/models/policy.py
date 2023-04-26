from typing import Optional, Any, Union
from pydantic import validator, PrivateAttr, Field
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, fee, carrier, intermediary
from ..db import lob as db_lob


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


class NewPolicyDTO(BasePolicy):
    carrier_same_as_application: Optional[bool] = Field(
        alias="carrierSameAsApplication"
    )
    carrier: Optional[carrier.CarrierRequestDTO]
    policy_number: Optional[str] = Field(alias="policyNumber", default="TBD")
    lob: str
    intermediaries_same_as_application: Optional[bool] = Field(
        alias="intermediariesSameAsApplication"
    )
    intermediaries: Optional[list[intermediary.IntermediaryRequestDTO]]
    inception_date: date = Field(alias="inceptionDate")
    expiration_date: date = Field(alias="expirationDate")
    policy_term: int = Field(alias="policyTerm")  # usually 12, but required
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit", default="months"
    )
    premium: decimal.Decimal
    fees: Optional[list[fee.PolicyLevelFeeRequestDTO]]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int] = Field(alias="daysToCancel")
    has_short_rate_terms: Optional[bool] = Field(alias="hasShortRateTerms")
    has_filings: Optional[bool] = Field(alias="hasFilings")
    custom_guid: Optional[str] = Field(alias="customGUID")
    _lob_uid: Optional[str] = PrivateAttr()

    # TODO in DB validation code: must have carrier if missing at application level
    @validator("carrier")
    def has_carrier(cls, v, values):
        if values["carrier_same_as_application"]:
            # ignored if same as application
            return None
        if not v:
            raise ValueError("WTF")  # TODO
        return v

    @validator("intermediaries")
    def ignore_if_same_as_application(cls, v, values):
        if values["intermediaries_same_as_application"]:
            # ignored if same as application
            return None
        return v

    def __init__(self, **data):
        super().__init__(**data)
        # if I'm going to hit the DB to validate the line of business (LOB),
        # I might as well pick up the LOB UID while I'm there.
        self._lob_uid = db_lob.ensure_existing_lob_and_retrieve_uid(self.lob)

    @property
    def lob_uid(self):
        return self._lob_uid


class PolicyResponseDTO(BasePolicy):
    # same as NewPolicyDTO, but add UID and make everything else optional
    # this allows us to reuse the field definitions in PatchPolicyDTO
    uid: str
    carrier_same_as_application: Optional[bool] = Field(
        alias="carrierSameAsApplication"
    )
    carrier: Optional[carrier.CarrierRequestDTO]
    policy_number: Optional[str] = Field(alias="policyNumber")
    lob: Optional[str]
    intermediaries_same_as_application: Optional[bool] = Field(
        alias="intermediariesSameAsApplication"
    )
    intermediaries: Optional[list[intermediary.IntermediaryRequestDTO]]
    inception_date: Optional[date] = Field(alias="inceptionDate")
    expiration_date: Optional[date] = Field(alias="expirationDate")
    policy_term: Optional[int] = Field(alias="policyTerm")  # usually 12, but required
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit"
    )
    premium: Optional[decimal.Decimal]
    fees: Optional[list[fee.PolicyLevelFeeRequestDTO]]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int] = Field(alias="daysToCancel")
    has_short_rate_terms: Optional[bool] = Field(alias="hasShortRateTerms")
    has_filings: Optional[bool] = Field(alias="hasFilings")
    custom_guid: Optional[str] = Field(alias="customGUID")


class PatchPolicyDTO(PolicyResponseDTO):
    # same as PolicyResponseDTO but add defaults, lob_uid, and validation
    policy_number: Optional[str] = Field(alias="policyNumber", default="TBD")
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit", default="months"
    )
    _lob_uid: Optional[str] = PrivateAttr()

    # TODO in DB validation code: must have carrier if missing at application level
    @validator("carrier")
    def has_carrier(cls, v, values):
        if values["carrier_same_as_application"]:
            # ignored if same as application
            return None
        if not v:
            raise ValueError("WTF")  # TODO
        return v

    @validator("intermediaries")
    def ignore_if_same_as_application(cls, v, values):
        if values["intermediaries_same_as_application"]:
            # ignored if same as application
            return None
        return v

    def __init__(self, **data):
        super().__init__(**data)
        # if I'm going to hit the DB to validate the line of business (LOB),
        # I might as well pick up the LOB UID while I'm there.
        if self.lob:
            self._lob_uid = db_lob.ensure_existing_lob_and_retrieve_uid(self.lob)
        else:
            self._lob_uid = None

    @property
    def lob_uid(self):
        return self._lob_uid


class Policy(BasePolicy):
    # fields not included in BasePolicy:
    uid: Optional[str]
    application_uid: Optional[str]
    carrier: Optional[carrier.Carrier]
    intermediaries: Optional[intermediary.Intermediary]
    fees: Optional[list[fee.PolicyLevelFee]]
    # lob_uid probably does not need to be a private attribute
    # it just made database queries and such easy in the moment
    # feel free to rethink, I'm not attached to it
    _lob_uid: Optional[str] = PrivateAttr()
    _has_new_uid: bool = PrivateAttr()

    @classmethod
    def from_dto(cls, obj: Union[NewPolicyDTO, PatchPolicyDTO]):
        """Create an Policy object out of an incoming DTO."""
        if isinstance(obj, NewPolicyDTO) and not obj.uid:
            result = cls(uid=f"pol_{KsuidMs()}", **obj.dict())
            result._lob_uid = obj.lob_uid
            result._has_new_uid = True
        else:
            result = cls(**obj.dict())
            result._lob_uid = obj.lob_uid
            result._has_new_uid = False
        return result

    def to_dto(self) -> PolicyResponseDTO:
        """Create a response DTO out of this object."""
        return PolicyResponseDTO(**self.dict())

    @classmethod
    async def from_uid(cls, uid: str):
        policy = cls(uid=uid)
        policy_record = await policy.get_record()
        policy.update_from_record(policy_record)
        return policy

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Policy object.
        self.get_record() will also include application_uid and lob_uid;
        if your dictionary includes that, Policy.from_record() will add it to the object.
        """
        translations = {"policy_uid": "uid", "lob_name": "lob"}
        d = {translations.get(k, k): v for k, v in record.items()}
        d["carrier"] = carrier.Carrier.from_uid(d.pop("carrier_uid"))
        result = cls(**d)
        result._lob_uid = d["lob_uid"]
        # TODO!! post-MVP, figure out intermediaries on a policy
        return result

    def update_from_record(self, record: dict):
        """
        If you have an Policy object, and a dictionary shaped like a database record,
        use this to udpate your Policy object with the values in the dictionary.
        self.get_record() will also include application_uid and lob_uid;
        if your dictionary includes that, self.update_from_record() will add it to the object.
        """
        # TODO consider: this is modify-in-place. do we want that?
        # used above in Policy.from_uid(uid)
        translations = {"policy_uid": "uid", "lob_name": "lob", "lob_uid": "_lob_uid"}
        d = {translations.get(k, k): v for k, v in record.items()}
        d["carrier"] = carrier.Carrier.from_uid(d.pop("carrier_uid"))
        # TODO!! post-MVP, figure out intermediaries on a policy
        for k, v in d.items():
            setattr(self, k, v)

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                if self._has_new_uid:
                    # is it really new? or have we seen this person before?
                    # NOTE!! we are very explicit here that, unlike with some other classes
                    # we do not currently and do not plan to do any fuzzy matching with policies
                    # it's just too fraught with difficulty
                    # we do include a custom_guid field for that reason. "feel free to send your own!"
                    if not self.custom_guid:
                        return None

                    record = cursor.execute(
                        """
                        select p.*, l.lob_name
                        from funnel.policy p
                            left join reference.lob l
                                on p.lob_uid = l.lob_uid
                        where p.custom_guid = %(custom_guid)s
                        """,
                        {"custom_guid": self.custom_guid},
                    ).fetchone()
                    return record

                record = cursor.execute(
                    """
                    select p.*, l.lob_name
                    from funnel.policy p
                        left join reference.lob l
                            on p.lob_uid = l.lob_uid
                    where policy_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                return record

    def to_record(self) -> Any:
        """Create a dictionary shaped like a database record out of this object."""
        d = super().to_record()
        for k, v in {"policy_uid": "uid", "lob_name": "lob"}.items():
            d[k] = d.pop(v)
        d["carrier_uid"] = d.pop("carrier")["uid"]
        d["fees"] = fee.fees_to_record(d["fees"])
        d["lob_uid"] = self.lob_uid
        # TODO!! post-MVP, figure out intermediaries on a policy
        d.pop("intermediaries", None)
        return d

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new policy.
        """
        record = self.to_record()
        record.pop("lob_name", None)
        query = db.insert(record.keys(), "funnel", "policy")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        self._has_new_uid = False
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch policy.
        """
        record = self.to_record()
        query = db.update(record.keys(), "policy_uid", "funnel", "policy")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        return

    def get_fee(self, fee_type: fee.PolicyLevelFeeType):
        if not self.fees:
            return None
        for each_fee in self.fees:
            if each_fee.type == fee_type:
                return each_fee.amount
        return None

    @property
    def lob_uid(self):
        return self._lob_uid

    @property
    def has_new_uid(self):
        return self._has_new_uid


from datetime import date
import decimal
from typing import Literal, Optional

from pydantic import PrivateAttr
from app.api.api_v1.db.lob import ensure_existing_lob_and_retrieve_uid
from . import base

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


class PolicyRequestDTO(base.PavoBase):
    carrierSameAsApplication: bool
    # Alias these
    policyNumber: str
    lob: str
    lob_uid: str = "lob_2NhNKTOm140PHTjp7qNCFrj7Sbu"  # BENJAMIN also hard coded this now as one thing missing from flow is saving / loading lOB dynamically as i dont know the business reqs around it
    intermediariesSameAsApplication: bool
    inceptionDate: str
    expirationDate: str
    policyTermUnit: str
    policyTerm: int
    premium: int
    fees: list[dict[str, str]]  # Note we arent even enforcing this too much
    customGuid: str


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
#     customGuid: Optional[str]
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
#         with db.pool.connection() as conn:
#             with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = cur.execute(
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
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_same_as_application = true
#                             , carrier_uid = null
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid},
#                     )
#                 elif self.carrier:
#                     # if user is updating the carrier, change it in the DB
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set carrier_uid = %(carrier_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "carrier_uid": self.carrier.uid},
#                     )
#                 elif existing_record["carrier_uid"]:
#                     # if there was a carrier set before, set it here as well
#                     self.carrier = RequestCarrier(uid=existing_record["carrier_uid"])
#                 # with intermediaries, if it's "same as application" but the application doesn't have any,
#                 # that's actually fine
#                 if self.intermediariesSameAsApplication:
#                     # intermediaries are ignored when same as application
#                     self.intermediaries = None
#                     # NOTE deleting leaves holes in the numbering, and I'm AOK with that
#                     cur.execute(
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
#                 elif self.intermediaries:
#                     max_intermediaries = 1 if self.has_ga else 2
#                     if len(self.intermediaries) > max_intermediaries:
#                         raise ValueError(
#                             "policy cannot list more than 2 intermedaries, "
#                             "or 1 if the agency connects to Pavo through a GA"
#                         )

#                     # NOTE that deleting and re-inserting leaves holes in the numbering, and I'm AOK with that
#                     cur.execute(
#                         """
#                         delete from funnel.policy_intermediary
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "intermediary_uid": self.intermediary.uid},
#                     )
#                     for intermediary in self.intermediaries:
#                         cur.execute(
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
#                 else:
#                     existing_intermediaries = cur.execute(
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
#                     cur.execute(
#                         """
#                         update funnel.policy
#                         set lob_uid = %(lob_uid)s
#                         where policy_uid = %(uid)s;
#                         """,
#                         {"uid": self.uid, "lob_uid": self.lob_uid},
#                     )
#                 else:
#                     self.lob = existing_record["lob_name"]
#                     self._lob_uid = existing_record["lob_uid"]
#                 # TODO how does a caller say "oh I didn't mean to add fees; let me use a PATCH to set them to None"?
#                 # this question may go for other fields as well
#                 # there's also no way to unset one of the "defaulted" fields, and add it back to "pleaseVerify"
#                 # but I'm not aprticularly worried about that one at the moment.
#                 if self.fees:
#                     cur.execute(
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
#                     cur.execute(
#                         sql.SQL(
#                             """
#                             update funnel.policy
#                             set {field} = %(value)s
#                             where policy_uid = %(uid)s;
#                             """
#                         ).format(field=sql.Identifier(field)),
#                         {"uid": self.uid, "value": v},
#                     )
#                 if something_new_verified:
#                     if not len(self.pleaseVerify):
#                         self._pleaseVerify = None
#                     cur.execute(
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
#                     application_please_verify = (
#                         cur.execute(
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
#                     cur.execute(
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
