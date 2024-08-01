from typing import Optional, Any
import decimal, json
from datetime import date
from pydantic import PrivateAttr, HttpUrl
from psycopg.rows import dict_row
from ksuid import KsuidMs
from app.utils import db
from . import (
    base,
    fee,
    quote_parameters as qp,
    policy_quote as pq,
)

# NOTE the usual pattern I've followed is to only import down the tree
# application can import policy, which can import carrier, which can import address
# that way I don't get into hot water with circular imports.
# following on that, then, the `_parent` attribute always has to be an Any type.
# but quotes import applications. at least that's what I'm trying for the moment.


class QuoteTermsResponseDTO(base.DTO):
    fees: Optional[decimal.Decimal] = None
    due_at_signing: decimal.Decimal
    amount_financed: decimal.Decimal
    number_of_payments: int
    payment_amount: decimal.Decimal
    first_payment_due: date
    effective_apr: decimal.Decimal

    class Config:
        json_encoders = {
            date: lambda v: v.isoformat(),  # convert date to string
            decimal.Decimal: lambda v: str(v),  # convert Decimal to string
        }


class QuoteTerms(base.PavoBase):
    # we can always remove fields later if they're not interesting
    fees: Optional[list[fee.ApplicationLevelFeeQuote]]
    due_at_signing: Optional[decimal.Decimal]
    amount_financed: Optional[decimal.Decimal]
    number_of_payments: Optional[int]
    payment_amount: Optional[decimal.Decimal]
    first_payment_due: Optional[date]
    base_interest_rate: Optional[decimal.Decimal]
    interest_rate: Optional[decimal.Decimal]
    finance_charge: Optional[decimal.Decimal]
    effective_apr: Optional[decimal.Decimal]

    def to_dto(self) -> QuoteTermsResponseDTO:
        return QuoteTermsResponseDTO(**self.dict())

    def to_record(self) -> str:
        return self.json()


class Agreement(base.PavoBase):
    url: Optional[HttpUrl]


class Agreements(base.PavoBase):
    unsigned: Optional[Agreement]
    signed: Optional[Agreement]

    def to_record(self) -> str:
        return self.json()


class BaseQuote(base.PavoBase):
    uid: Optional[str]
    # NOTE provider, quote terms, and policies left for subclasses
    verified: Optional[bool]
    please_verify: Optional[dict[str, dict[str, Any]]]
    accepted: Optional[bool]
    agreements: Optional[Agreements]


class QuoteResponseDTO(BaseQuote, base.DTO):
    provider: Optional[str]
    provider_short_name: Optional[str]
    quote_terms: Optional[QuoteTermsResponseDTO]
    policies: Optional[list[pq.PolicyQuoteResponseDTO]]


class Quote(BaseQuote):
    application_uid: Optional[str]  # convenience
    provider_uid: Optional[str]  # convenience
    parameters: Optional[qp.QuoteParameters]
    declined: Optional[bool]
    declination_details: Optional[Any]
    errored: Optional[bool]
    error_details: Optional[Any]
    refreshed: Optional[bool]
    quote_terms: Optional[QuoteTerms]
    policies: Optional[list[pq.PolicyQuote]]
    # NOTE external_identifiers are from the provider, not the client
    agreements_refreshed: Optional[bool]
    external_identifiers: Optional[dict]
    agency_uid: Optional[str]  # convenience
    _parent: Optional[Any] = PrivateAttr()
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    class Config:
        # NOTE required because _parent is type Any
        arbitrary_types_allowed = True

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

    def to_dto(self) -> QuoteResponseDTO:
        d = self.dict()
        d["provider"] = self.parameters.provider_name
        d["provider_short_name"] = self.parameters.provider_short_name
        if self.quote_terms:
            d["quote_terms"] = QuoteTerms.to_dto(self.quote_terms)
        if self.policies:
            d["policies"] = [pq.PolicyQuote.to_dto(policy) for policy in self.policies]
        if isinstance(self.please_verify, dict):
            d["please_verify"] = {
                endpoint: {
                    base.snake_to_camel(field): value
                    for field, value in defaults.items()
                }
                for endpoint, defaults in self.please_verify.items()
            }
        return QuoteResponseDTO(**d)

    # NOTE no from_dto() method; there is no request DTO.
    # we generate these ourselves. (see below!)

    @classmethod
    def from_application(cls, obj: Any, quote_params: qp.QuoteParameters):
        """
        Create a Quote object out of an application and quote parameters.
        """
        uid = f"qt_{KsuidMs()}"
        d = {
            "uid": uid,
            "provider_uid": quote_params.provider_uid,
            "parameters": quote_params,
            "refreshed": False,
            "policies": list(pq.PolicyQuote.yield_from_application(obj, quote_uid=uid)),
            "verified": False,  # default to False until proven otherwise
            "agency_uid": obj.agency_uid,
            "agreements_refreshed": False,
            # after we refresh the quote from the provider, we will have
            # declined, declination_details, errored, error_deatils, quote_terms, please_verify, and external_identifiers
            # policies are refreshed at that time as well of course
            # later we get/update agreements, and set accepted to true
            # TODO open question, in postgres how are nulls counted in boolean fields?
            # depending on the answer, maybe set the booleans here or in the defaults above.
        }
        this = cls(**d)
        for policy_quote in this.policies:
            policy_quote._parent = this
        this._parent = obj
        this._new = True
        this._synced_with_db = False
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        this = cls(uid=uid, new=False)
        this_record = await this.get_record()
        await this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    async def save_to_db_and_update_policy_quote_ids(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new quote.
        Also saves all its policy quote children and populates their IDs from the DB.
        """
        record = self.to_record()
        record.pop("agency_uid", None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "funnel", "quote")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # logger.info("individual quote being saved",query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        for policy_quote in self.policies:
            await policy_quote.save_to_db_and_update_object_id()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Also updates the policy quotes.
        """
        record = self.to_record()
        record.pop("agency_uid", None)
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "quote_uid", "funnel", "quote")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        for policy_quote in self.policies:
            await policy_quote.update_db()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    async def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into a Quote object.
        Does not set `_parent`, `_new` or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        # NOTE QUESTION not entirely sure when we'd use this
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        d = {translations.get(k, k): v for k, v in record.items()}
        result = cls(**d)
        pq_records = await result.get_policy_quote_records()
        if len(pq_records):
            result.update_policy_quotes_from_records(pq_records)
        return result

    async def update_from_record(
        self,
        record: dict,
        update_policy_quotes: bool = True,
    ):
        """
        If you have a Quote object, and a dictionary shaped like a database record,
        use this to update your Quote object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        # NOTE LATER CONSIDER REFACTOR:
        # throughout, I use the pattern of cls.from_uid(uid):
        # it first creates a barebones class instance with just the UID,
        # and then updates it with the details from a record pulled from the DB.
        # I painted myself into this approach. 🎨
        # I got there because I'd made self.get_record() an object method,
        # instead of a class method.
        # because of that I had to first create an instance of the class
        # from which to even call self.get_record(),
        # and then I could update that record.
        # a much better pattern would probably be to simply make cls.get_record() a class method,
        # and then use cls.from_record() and be done.
        # FastAPI makes it very convenient to recursively turn a dictionary into a class.
        # it's beautiful. ✨ (actually maybe it's pydantic that does it. tomayto tomahto. 🍅)
        # if I'm updating the class after the fact though, I have to do all this myself.
        # that's bad code smell 🐟, and puts more work on our code base.
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        d = {translations.get(k, k): v for k, v in record.items()}
        if d.get("parameters", None):
            d["parameters"] = qp.QuoteParameters(**d["parameters"])
        if d.get("quote_terms", None):
            d["quote_terms"] = QuoteTerms(**d["quote_terms"])
        for k, v in d.items():
            if hasattr(self, k):
                # added the hasattr check so we dont fail with application uid coming in from db.
                # (also added it everywhere else because of created_at and updated_at!)
                setattr(self, k, v)
        if update_policy_quotes:
            records = await self.get_policy_quote_records()
            self.update_policy_quotes_from_records(records)
        self._synced_with_db = None
        return

    def update_policy_quotes_from_records(self, records: dict):
        """
        If you have a Quote object, and a list of dictionaries
        each shaped like a policy_quote database record,
        use this to update your Quote object with the policy quotes from those records.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        self.policies = (
            [pq.PolicyQuote.from_record(record) for record in records]
            if len(records)
            else None
        )
        for policy in self.policies:
            policy._parent = self
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        assert self.uid is not None, "must have quote UID to populate from DB"
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select qt.*, app.agency_uid
                    from funnel.quote qt
                        left join funnel.application app
                            on qt.application_uid = app.application_uid
                    where qt.quote_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    async def get_policy_quote_records(self) -> Optional[dict]:
        """
        Get an list of any existing database records of policy quotes
        associated with this object in the DB.
        If none exist, returns an empty list.
        """
        assert (
            self.uid is not None
        ), "must have quote UID to retrieve quote policy records from the database"
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    "select * from funnel.policy_quote where quote_uid = %(uid)s;",
                    {"uid": self.uid},
                )
                return await cursor.fetchall()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = super().to_record()
        translations = {"quote_uid": "uid", "quote_parameters": "parameters"}
        for k, v in translations.items():
            record[k] = record.pop(v)
        record.pop("policies", None)
        if self.parent:
            record["application_uid"] = self.parent.uid
        for field in ["please_verify", "external_identifiers"]:
            if hasattr(self, field):
                record[field] = json.dumps(getattr(self, field), cls=base.FixJSON)
        return record

    def get_policy_quote(self, policy_uid: str) -> Optional[pq.PolicyQuote]:
        if not self.policies:
            return None
        these = {this.policy_uid: this for this in self.policies}
        return these.get(policy_uid, None)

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


async def get_application_uid_from_quote_uid(quote_uid: str) -> Optional[str]:
    """
    Get corresponding application uid for a quote uid.
    """

    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        # Use a dictionary row factory when creating the cursor
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select application_uid
                from funnel.quote
                where quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            record = await cursor.fetchone()
    if record:
        return record["application_uid"]
    return None


async def get_agreements(quote_uid: str) -> Agreements:
    """
    Get any agreements (signed and/or unsigned) associated with this quote in the db.
    If none exist, returns an empty Agreements object.
    """
    # TODO MAYBE reconsider Agreement vs Agreements and so on.
    # I like it for our external-facing API but then it gets confusing internally.
    # consider another word internally?
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select agreements
                from funnel.quote
                where quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            record = await cursor.fetchone()
            assert record is not None, "quote exists"
    if record:
        return Agreements(**record["agreements"])
    return Agreements()


async def get_quote_uids_from_application_uid(
    application_uid: str,
) -> list[dict[str, Any]]:
    """
    Get all the quote UIDs in the database associated with this application UID.
    If none exist, returns an empty list.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select qt.quote_uid
                from funnel.quote qt
                where qt.application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            quotes = await cursor.fetchall()
            return [quote["quote_uid"] for quote in quotes]


async def get_quote_records(application_uid: str) -> list[dict[str, Any]]:
    """
    Get all the quote records in the database associated with this application.
    If none exist, returns an empty list.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                select qt.*, app.agency_uid
                from funnel.quote qt
                    left join funnel.application app
                        on qt.application_uid = app.application_uid
                where app.application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            return await cursor.fetchall()


async def mark_quote_accepted(quote_uid: str):
    """
    Mark a quote as accepted in the database.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                update funnel.quote
                set accepted = True
                where quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            await connection.commit()
    return


# Get all quotes by application uid.
async def get_quotes_by_application_uid(
    application_uid: str,
) -> list[QuoteResponseDTO]:
    records = await get_quote_records(application_uid)
    quotes = [await Quote.from_record(record) for record in records]
    # Now we want to convert them all to dtos and then grab just the QuoteTermsResponseDTO and return that as a list
    # First step convert the whole quote to a dto
    quotesDtos = [quote.to_dto() for quote in quotes]

    return quotesDtos


async def get_insured_state_code(quote_uid: str) -> Optional[str]:
    """
    Retrieves the state code of the insured for a given quote.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            # Step 2: Get application_uid from funnel.quote
            await cursor.execute(
                """
                SELECT application_uid
                FROM funnel.quote
                WHERE quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            application_record = await cursor.fetchone()

            if not application_record:
                return None  # Quote ID not found

            # Step 3: Get insured_uid from funnel.application
            await cursor.execute(
                """
                SELECT insured_uid
                FROM funnel.application
                WHERE application_uid = %(application_uid)s;
                """,
                {"application_uid": application_record["application_uid"]},
            )
            insured_record = await cursor.fetchone()

            if not insured_record:
                return None  # Application ID not found

            # Step 4: Get addresses from reference.insured
            await cursor.execute(
                """
                SELECT addresses
                FROM reference.insured
                WHERE insured_uid = %(insured_uid)s;
                """,
                {"insured_uid": insured_record["insured_uid"]},
            )
            address_record = await cursor.fetchone()

            if not address_record or not address_record["addresses"]:
                return None  # Insured ID not found or no address recorded

            # Step 5: Parse the JSON for the state code
            addresses = address_record["addresses"]
            business_address = addresses.get("business", {})
            state_code = business_address.get("state")

            # Step 6: Return the state code in uppercase
            return state_code.upper() if state_code else None
        
async def get_agency(quote_uid: str) -> Optional[str]:
    """
    Retrieves the Agency for a given quote.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            
            await cursor.execute(
                """
                SELECT agy.agency_name
                FROM reference.agency as agy
                INNER JOIN funnel.application as app
                    ON app.agency_uid = agy.agency_uid
                INNER JOIN funnel.quote as quo
                    ON quo.application_uid = app.application_uid
                WHERE quo.quote_uid = %(quote_uid)s;
                """,
                {"quote_uid": quote_uid},
            )
            agency_record = await cursor.fetchone()

            return agency_record["agency_name"]
