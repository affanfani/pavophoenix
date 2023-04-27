from typing import Optional, Any, Generator
import decimal
from datetime import date
from copy import deepcopy
from pydantic import Field, PrivateAttr, HttpUrl
from psycopg.rows import dict_row
from ksuid import KsuidMs
from app.utils import db
from . import (
    base,
    application as appl,
    fee,
    policy as pol,
    quote_parameters as qp,
)


class QuoteTermsResponseDTO(base.PavoBase):
    fees: Optional[list[fee.ApplicationLevelFeeQuote]]
    due_at_signing: Optional[decimal.Decimal] = Field(alias="dueAtSigning")
    amount_financed: Optional[decimal.Decimal] = Field(alias="amountFinanced")
    # TODO change this from number_payments to number_of_payments
    # and let Dais know about the change
    number_of_payments: Optional[int] = Field(alias="numberOfPayments")
    payment_amount: Optional[decimal.Decimal] = Field(alias="paymentAmount")
    first_payment_due: Optional[date] = Field(alias="firstPaymentDue")


class QuoteTerms(QuoteTermsResponseDTO):
    # we can always remove fields later if they're not interesting
    base_interest_rate: Optional[decimal.Decimal]
    interest_rate: Optional[decimal.Decimal]
    finance_charge: Optional[decimal.Decimal]
    effective_apr: Optional[decimal.Decimal]

    def to_dto(self) -> QuoteTermsResponseDTO:
        return QuoteTermsResponseDTO(**self.dict())

    def to_record(self) -> str:
        return self.json()


class BasePolicyQuote(base.PavoBase):
    policy_uid: Optional[str] = Field(alias="policyUID")
    due_at_signing: Optional[decimal.Decimal] = Field(alias="dueAtSigning")
    amount_financed: Optional[decimal.Decimal] = Field(alias="amountFinanced")
    defaulted: Optional[dict[str, Any]]


class PolicyQuoteResponseDTO(BasePolicyQuote):
    fees: Optional[list[fee.PolicyLevelFeeQuote]]


class PolicyQuote(BasePolicyQuote):
    id: Optional[str]
    quote_uid: Optional[str]
    _quote: Optional[Any]  # really a Quote, defined below
    _synced_with_db: Optional[bool] = PrivateAttr()

    def to_dto(self) -> PolicyQuoteResponseDTO:
        d = self.dict()
        # NOTE currently the financing rules are very simple for policy-level fees
        # hence the simple rule here
        # but I want this to be able to vary by provider in the future,
        # should we so choose
        if not self.fees:
            d["fees"] = [
                fee.PolicyLevelFeeQuote.from_fee(fee_amount)
                # TODO!! implement quote.application and application.get_policy()
                for fee_amount in self.quote.application.get_policy(
                    self.policy_uid
                ).fees
            ]
        return PolicyQuoteResponseDTO(**d)

    @classmethod
    def from_quote(
        cls, obj: Any, policy_uid: str
    ):  # obj is really a Quote, defined below
        d = {"policy_uid": policy_uid, "quote_uid": obj.uid}
        result = cls(**d)
        result._quote = obj
        result._synced_with_db = False
        return result

    @classmethod
    async def from_id(cls, id: int):
        """
        Creates a PolicyQuote from the database given a policy_quote_id.
        **Does not** populate the `_quote` field;
        the constructors are defined further down in the Python file.
        You will have to do that yourself.
        """
        policy_quote = cls(id=id)
        policy_quote_record = await policy_quote.get_record()
        policy_quote.update_from_record(policy_quote_record, update_policy=True)
        policy_quote._quote = None
        policy_quote._synced_with_db = True
        return policy_quote

    async def save_to_db_and_update_object_id(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new policy.
        """
        record = self.to_record()
        record.pop("policy_quote_id", None)
        query = db.insert(record.keys(), "funnel", "policy_quote")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                self.id = cursor.execute(query, record).fetchone()["policy_quote_id"]
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its ID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch policy.
        """
        record = self.to_record()
        query = db.update(record.keys(), "policy_quote_id", "funnel", "policy_quote")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an PolicyQuote object.
        **Does not** populate the `_quote` field;
        the constructors are defined further down in the Python file.
        You will have to do that yourself.
        """
        # NOTE QUESTION not entirely sure when we'd use this
        translations = {"policy_quote_id": "id"}
        d = {translations.get(k, k): v for k, v in record.items()}
        result = cls(**d)
        result._quote = None
        # NOTE unknown w/in this function whether it's technically synced with the DB
        result._synced_with_db = None
        return result

    async def update_from_record(self, record: dict):
        """
        If you have an PolicyQuote object, and a dictionary shaped like a database record,
        use this to udpate your PolicyQuote object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {"policy_quote_id": "id"}
        d = {translations.get(k, k): v for k, v in record.items()}
        for k, v in d.items():
            setattr(self, k, v)
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        assert self.id is not None, "must have policy quote ID to populate from DB"
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                record = cursor.execute(
                    """
                    select *
                    from funnel.policy_quote
                    where policy_quote_id = %(id)s;
                    """,
                    {"id": self.id},
                ).fetchone()
                return record

    def to_record(self) -> Any:
        """Create a dictionary shaped like a database record out of this object."""
        d = super().to_record()
        d["policy_quote_id"] = d.pop("id")
        d["fees"] = fee.fees_to_record(d["fees"])
        return d

    @property
    def quote(self):
        return self._quote

    @property
    def synced_with_db(self):
        return self._synced_with_db


class Agreement(base.PavoBase):
    url: Optional[HttpUrl]


class Agreements(base.PavoBase):
    unsigned: Optional[Agreement]
    signed: Optional[Agreement]


class BaseQuote(base.PavoBase):
    uid: Optional[str]
    verified: Optional[bool]
    # policies and quote terms left for subclasses
    please_verify: Optional[dict[str, list[str]]]
    agreements: Optional[Agreements]


class QuoteResponseDTO(BaseQuote):
    policies: Optional[list[PolicyQuoteResponseDTO]]
    provider: Optional[str]
    quote_terms = Optional[QuoteTermsResponseDTO] = Field(alias="quoteTerms")


class Quote(BaseQuote):
    application_uid: Optional[str]
    application: Optional[appl.InternalApplication]
    provider_uid: Optional[str]  # convenience
    parameters: Optional[qp.QuoteParameters]
    policies: Optional[list[PolicyQuote]]
    declined: Optional[bool]
    declination_details: Optional[Any]
    errored: Optional[bool]
    error_details: Optional[Any]
    quote_terms = Optional[QuoteTerms]
    dirty: Optional[bool]
    ga_intermediary_uid: Optional[str]
    ga_short_name: Optional[str]
    external_id: Optional[str]
    _synced_with_db: Optional[bool] = PrivateAttr()

    def to_dto(self) -> QuoteResponseDTO:
        d = self.dict()
        if self.application:
            if self.application.fees:
                d["fees"] = [
                    fee.ApplicationLevelFeeQuote.from_fee(fee_amount)
                    for fee_amount in self.application.fees
                ]
        d["policies"] = [PolicyQuoteResponseDTO(**policy) for policy in d["policies"]]
        d["provider"] = self.parameters.provider_name
        return QuoteResponseDTO(**d)

    @classmethod
    async def yield_from_application(cls, obj: appl.InternalApplication) -> Generator:
        for quote_parameters in qp.generate_quote_parameters(obj):
            yield cls.from_application(obj, quote_params=quote_parameters)

    @classmethod
    async def from_application(
        cls, obj: appl.InternalApplication, quote_params: qp.QuoteParameters
    ):
        """Create a Quote object out of an application and quote parameters."""
        d = {
            "uid": f"qt_{KsuidMs()}",
            "verified": False,  # default to False until proven otherwise
            "policies": [PolicyQuote.from_policy(policy) for policy in obj.policies],
            "application_uid": obj.uid,
            "application": deepcopy(obj),
            "provider_uid": quote_params.provider_uid,
            "parameters": deepcopy(quote_params),
            # TODO in the appl.InternalApplication code, add ga_intermediary_uid and ga_short_name from the agency
            # maybe as a PrivateAttr, maybe not
            # if not you can remove the line below
            "ga_intermediary_uid": obj.ga_intermediary_uid,
            "ga_short_name": obj.ga_short_name,
            # external_id is set by the provider, as are quote terms of course
            # leave please_verify for after retrieving quote
            # TODO open question, in postgres how are nulls counted in boolean fields?
            # depending on the answer, maybe set the booleans here or in the defaults above.
        }
        result = cls(**d)
        result._synced_with_db = False

    @classmethod
    async def from_id(cls, uid: str):
        quote = cls(uid=uid)
        quote_record = await quote.get_record()
        await quote.update_from_record(quote_record, update_application=True)
        quote._synced_with_db = True
        return quote

    async def save_to_db_and_update_policy_quote_ids(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new policy.
        """
        record = self.to_record()
        for skip in ["ga_intermediary_uid", "ga_short_name"]:
            record.pop(skip, None)
        query = db.insert(record.keys(), "funnel", "quote")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        for policy_quote in self.policies:
            policy_quote.save_to_db_and_update_object_id()
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch policy.
        """
        record = self.to_record()
        for skip in ["ga_intermediary_uid", "ga_short_name"]:
            record.pop(skip, None)
        query = db.update(record.keys(), "quote_uid", "funnel", "quote")
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: print(query.as_string(cursor))
                cursor.execute(query, record)
        for policy_quote in self.policies:
            policy_quote.update_db()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    async def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into a Quote object.
        """
        # NOTE QUESTION not entirely sure when we'd use this
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        d = {translations.get(k, k): v for k, v in record.items()}
        d["application"] = await appl.InternalApplication.from_uid(d["application_uid"])
        result = cls(**d)
        pq_records = await result.get_policy_quote_records()
        if pq_records:
            result.update_policy_quotes_from_records(pq_records)
        # NOTE unknown w/in this function whether it's technically synced with the DB
        result._synced_with_db = None
        return result

    async def update_from_record(
        self,
        record: dict,
        update_policy_quotes: bool = True,
        update_application: bool = False,
    ):
        """
        If you have a Quote object, and a dictionary shaped like a database record,
        use this to update your Quote object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        d = {translations.get(k, k): v for k, v in record.items()}
        if update_application:
            d["application"] = await appl.InternalApplication.from_uid(
                d["application_uid"]
            )
        for k, v in d.items():
            setattr(self, k, v)
        if update_policy_quotes:
            records = self.get_policy_quote_records()
            self.update_policy_quotes_from_records(records)
        # NOTE unknown w/in this function whether it's technically synced with the DB
        # but if it was, it's changed now lol
        self._synced_with_db = None
        return

    def update_policy_quotes_from_records(self, records: dict):
        self.policies = [PolicyQuote.from_record(record) for record in records]
        # NOTE unknown w/in this function whether it's technically synced with the DB
        # but if it was, it's changed now lol
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        assert self.uid is not None, "must have quote UID to populate from DB"
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                record = cursor.execute(
                    """
                    select q.*
                        , ga.intermediary_uid as ga_intermediary_uid
                        , ga.short_name as ga_short_name
                    from funnel.quote q
                        left join funnel.application app
                            on q.application_uid = app.application_uid
                        left join reference.agency agcy
                            on app.agency_uid = agcy.agency_uid
                        left join reference.general_agency ga
                            on agcy.ga_uid = ga.ga_uid
                    where quote_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchone()
                return record

    async def get_policy_quote_records(self) -> Optional[dict]:
        """
        Get an list of any existing database records of policy quotes
        associated with this object in the DB.
        Returns None if there are none.
        """
        assert self.uid is not None, "must have quote UID to populate from DB"
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                records = cursor.execute(
                    """
                    select *
                    from funnel.policy_quote
                    where quote_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                ).fetchall()
        return None if not len(records) else records

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        d = super().to_record()
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        for k, v in translations.items():
            d[k] = d.pop(v)
        for skip in ["application", "policies"]:
            d.pop(skip, None)
        return d

    def to_policy_quote_records(self) -> list[dict[str, Any]]:
        """Create a list of dictionaries shaped like a database recordset out of this object's policy quotes."""
        return [policy_quote.to_record() for policy_quote in self.policies]

    @property
    def synced_with_db(self):
        return self._synced_with_db
