import decimal, json, os
from typing import Optional, Any, Generator

from pydantic import Field, PrivateAttr
from psycopg.rows import dict_row
from aws_lambda_powertools import Metrics, Logger, Tracer

from app.utils import db
from . import base, fee


# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))
metrics = Metrics()


class PolicyQuoteResponseDTO(base.DTO):
    policy_uid: Optional[str] = Field(alias="uid")
    fees: Optional[list[fee.PolicyLevelFeeQuote]]
    due_at_signing: Optional[decimal.Decimal]
    amount_financed: Optional[decimal.Decimal]


class PolicyQuote(base.PavoBase):
    # NOTE yes you can generally find quote_uid by self.parent.uid
    # but at inital creation there generally is no quote yet, even
    # we create the policy quotes on the way to creating it.
    # so it's nice and clean to include quote_uid here.
    id: Optional[str]
    quote_uid: Optional[str]
    policy_uid: Optional[str]
    fees: Optional[list[fee.PolicyLevelFeeQuote]]
    due_at_signing: Optional[decimal.Decimal]
    amount_financed: Optional[decimal.Decimal]
    defaulted: Optional[dict[str, Any]]
    _parent: Optional[Any] = PrivateAttr()
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def __init__(self, **data):
        """
        This class is internal-only.
        So there is no harm in allowing its constructor to set private attributes.
        """
        super().__init__(**data)
        for private_attribute in ["parent", "new", "synced_with_db"]:
            if private_attribute in data:
                setattr(self, f"_{private_attribute}", data[private_attribute])
        return

    def to_dto(self) -> PolicyQuoteResponseDTO:
        return PolicyQuoteResponseDTO(**self.dict())

    # NOTE no from_dto() method; there is no request DTO.
    # we generate these ourselves.

    @classmethod
    def yield_from_application(cls, obj: Any, quote_uid: str) -> Generator:
        for policy in obj.policies:
            yield cls.from_application(obj, policy_uid=policy.uid, quote_uid=quote_uid)

    @classmethod
    def from_application(cls, obj: Any, policy_uid: str, quote_uid: str):
        """Does not set the parent quote object. At this point there generally is none yet."""
        this_policy = obj.get_policy(policy_uid)
        if not this_policy:
            raise Exception(
                f"there is no policy '{policy_uid}' for application '{obj.uid}'"
            )
        # NOTE currently the financing rules are very simple for policy-level fees
        # hence the simple rule here
        # but I want to be able to vary this by provider in the future if we want
        # so the answer to "is this fee financed or not?" lives in the policy quote, not the policy
        fees = (
            [
                fee.PolicyLevelFeeQuote.from_fee(fee_amount)
                for fee_amount in this_policy.fees
            ]
            if this_policy.fees
            else None
        )
        this = cls(quote_uid=quote_uid, policy_uid=policy_uid, fees=fees)
        this._new = True
        this._synced_with_db = False
        return this

    @classmethod
    async def from_uids(cls, quote_uid: str, policy_uid: str):
        """
        Creates a PolicyQuote from the database given a quote_uid and policy_uid.
        **Does not** populate the `_parent` field.
        You will have to do that yourself with the resulting object.
        """
        record = await cls.get_record_from_uids(quote_uid, policy_uid)
        this = cls.from_record(record)
        this._new = False
        this._synced_with_db = True
        return this

    @classmethod
    async def from_id(cls, id: int):
        """
        Creates a PolicyQuote from the database given a policy_quote_id.
        **Does not** populate the `_parent` field.
        You will have to do that yourself with the resulting object.
        """
        this = cls(id=id, new=False)
        this_record = await this.get_record()
        this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    async def save_to_db_and_update_object_id(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new policy.
        """
        record = self.to_record()
        record.pop("policy_quote_id", None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "funnel", "policy_quote", returning="*")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                saved_record = await cursor.fetchone()
                self.id = saved_record["policy_quote_id"]
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its ID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch policy.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "policy_quote_id", "funnel", "policy_quote")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an PolicyQuote object.
        Does not set `_parent`, `_new` or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        translations = {"policy_quote_id": "id"}
        d = {translations.get(k, k): v for k, v in record.items()}
        return cls(**d)

    def update_from_record(self, record: dict):
        """
        If you have an PolicyQuote object, and a dictionary shaped like a database record,
        use this to udpate your PolicyQuote object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {"policy_quote_id": "id"}
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("fees", None):
            d["fees"] = [
                fee.PolicyLevelFeeQuote.from_fee(fee_amount) for fee_amount in d["fees"]
            ]
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)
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
                if self.id:
                    await cursor.execute(
                        """
                        select *
                        from funnel.policy_quote
                        where policy_quote_id = %(id)s;
                        """,
                        {"id": self.id},
                    )
                    record = await cursor.fetchone()
                elif self.parent and self.policy_uid:
                    record = await PolicyQuote.get_record_from_uids(
                        self.parent.uid, self.policy_uid
                    )
                else:
                    raise Exception(
                        "must have either policy_quote_id "
                        "or both quote_uid and policy_uid "
                        "to retrieve a policy_quote record from the database"
                    )
                return record

    @classmethod
    async def get_record_from_uids(cls, quote_uid: str, policy_uid: str):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select *
                    from funnel.policy_quote
                    where quote_uid = %(quote_uid)s
                        and policy_uid = %(policy_uid)s;
                    """,
                    {"quote_uid": quote_uid, "policy_uid": policy_uid},
                )
                record = await cursor.fetchone()
        return record

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""

        record = super().to_record()
        record["policy_quote_id"] = record.pop("id")
        record["quote_uid"] = self.parent.uid
        if self.fees:
            record["fees"] = fee.fees_to_record(self.fees)
        if isinstance(self.defaulted, dict):
            # TODO LATER there could be field type issues here
            # I know base.FixJSON makes decimals into strings
            # for the record, we'd expect this to be used for things like
            # "ABC Finance Company thought this might be the answer. is that right?"
            # and then the user has a chance to verify.
            record["defaulted"] = json.dumps(self.defaulted, cls=base.FixJSON)
        return record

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

    @property
    def synced_with_db(self):
        if not hasattr(self, "_synced_with_db"):
            return None
        return self._synced_with_db
