import decimal, json
from typing import Optional, Literal, Any, Union
from datetime import date

from ..exceptions.exceptions import InternalException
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
    effective_date: Optional[date]
    expiration_date: Optional[date]
    policy_term: Optional[int]
    policy_term_unit: Optional[Literal["days", "months", "years"]]
    premium: Optional[decimal.Decimal]
    # fees added in subclasses
    minimum_earned_percent: Optional[decimal.Decimal]
    days_to_cancel: Optional[int] = 10
    has_short_rate_terms: Optional[bool] = False
    has_filings: Optional[bool] = False
    auditable_policy: Optional[bool] = False
    custom_guid: Optional[str]
    description: Optional[str]
    is_endorsement: Optional[bool] = False

class NewPolicy(BasePolicy, base.DTO):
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
    effective_date: date
    expiration_date: Optional[date]
    policy_term: Optional[int]  # usually 12, but required
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit", default="months"
    )
    premium: decimal.Decimal
    fees: Optional[fee.PolicyFeesDTO]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int] = 10
    has_short_rate_terms: Optional[bool] = False
    has_filings: Optional[bool] = False
    auditable_policy: Optional[bool] = False
    custom_guid: Optional[str]
    description: Optional[str]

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

class NewPolicyDTO(NewPolicy, base.DTO):
    fees: Optional[list[fee.PolicyLevelFeeRequestDTO]]

class PolicyResponse(BasePolicy, base.DTO):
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
    effective_date: Optional[date]
    expiration_date: Optional[date]
    policy_term: Optional[int]
    policy_term_unit: Optional[Literal["days", "months", "years"]] = Field(
        alias="policyTermUnit"
    )
    premium: Optional[decimal.Decimal]
    fees: Optional[fee.PolicyFeesDTO]
    minimum_earned_percent: Optional[decimal.Decimal] = Field(
        alias="minimumEarnedPercent"
    )
    days_to_cancel: Optional[int]
    has_short_rate_terms: Optional[bool]
    has_filings: Optional[bool]
    auditable_policy: Optional[bool]
    custom_guid: Optional[str]
    description: Optional[str]

class PolicyResponseDTO(PolicyResponse, base.DTO):
    fees: Optional[list[fee.PolicyLevelFeeResponseDTO]]

class PatchPolicyDTO(NewPolicyDTO):
    # same as NewPolicyDTO but add defaults and validation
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
    lob: Optional[str]
    lob_uid: Optional[str]
    description: Optional[str]
    is_endorsement: Optional[bool]
    is_cancellation: Optional[bool]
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
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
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
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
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
            record["policy_uid"], level="Policy"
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
                """
                select pol.*, lob.lob_name 
                from funnel.policy as pol
                left join reference.lob as lob
                    on pol.lob_uid = lob.lob_uid
                where pol.application_uid = %(application_uid)s;
                """,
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

async def save_endorsement(application_uid, policy_obj):
        newPolID = f"pol_{KsuidMs()}"
        newEffectiveDate = policy_obj.effective_date.isoformat()
        newPremium = str(policy_obj.premium)
        newPolicyNumber = policy_obj.policy_number
        fees_obj = fee.fees_to_record(policy_obj.fees)
        lob_uid = await db_lob.ensure_existing_lob_and_retrieve_uid(policy_obj.lob)
        description = policy_obj.description
        new_policy = await Policy.from_dto(policy_obj)
        
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor() as cursor:
                    query = """
                        INSERT INTO funnel.policy (
                            policy_uid, application_uid, carrier_same_as_application, carrier_uid,
                            policy_number, lob_uid, intermediaries_same_as_application, effective_date,
                            expiration_date, policy_term, policy_term_unit, premium, fees,
                            minimum_earned_percent, days_to_cancel, has_short_rate_terms, has_filings, auditable_policy,
                            custom_guid, is_endorsement, description
                        )
                        SELECT
                            %s,
                            application_uid, carrier_same_as_application, carrier_uid,
                            %s, lob_uid, intermediaries_same_as_application, 
                            %s, 
                            expiration_date, policy_term, policy_term_unit, 
                            %s, -- Set your new premium here
                            %s, -- Set your new fees here
                            minimum_earned_percent, days_to_cancel, has_short_rate_terms, has_filings, auditable_policy,
                            custom_guid, true, %s
                        FROM funnel.policy
                        WHERE application_uid = %s
                            AND lob_uid = %s -- specify the lob_uid
                            AND (is_endorsement IS NULL OR is_endorsement = FALSE)
                            AND (is_cancellation IS NULL OR is_cancellation = FALSE)
                        LIMIT 1;
                        """
                    
                    params = (newPolID, newPolicyNumber, newEffectiveDate, newPremium, fees_obj, description, application_uid, lob_uid,)
                    
                    await cursor.execute(query, params)
                    
                    await connection.commit()
            
            return new_policy
        
        except Exception as e:
            raise InternalException()