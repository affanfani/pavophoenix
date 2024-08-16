from datetime import datetime

from typing import Literal, Optional, Any, Union
from pydantic import validator, PrivateAttr
from psycopg.rows import dict_row
from ksuid import KsuidMs

from ..exceptions.exceptions import BadRequestException, InternalException
from app.utils import db
from app.utils.validators import validate_email
from app.utils.signature import cancel_invite
from ..models import (
    base,
    insured as insd,
    policy as pol,
    intermediary as inty,
    carrier as carr,
    quote as qt,
    fee,
    agency as agcy,
)

#from ..models.finance_agreement import FinanceAgreement

# NOTE originally had a BaseApplication
# but everything changed from one subclass to the next

class NewApplication(base.DTO):
    # currently call calls come from Dais
    # in the near future, all calls will come from partners
    # long-term, some may not; so partner_uid is optional.
    uid: Optional[str]
    partner_uid: Optional[str]
    agency_uid: str
    broker_email: Optional[str]
    is_endorsement: Optional[bool]
    is_cancellation: Optional[bool]
    type: Optional[Literal["Commercial", "Personal"]]
    insured: Optional[insd.InsuredRequestDTO]
    carrier: Optional[carr.CarrierRequestDTO]
    intermediaries: Optional[list[inty.NumberedIntermediaryRequestDTO]]
    policies: list[pol.NewPolicy]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]
    broker_signature_email: Optional[str]
    insured_signature_email: Optional[str]
    custom_guid: Optional[str]

    @validator("intermediaries")
    def validate_intermediary_numbering(cls, v):
        if v is None:
            return v
        if not v:
            return v
        
        return check_intermediary_numbering(v)
    
    @validator("broker_email")
    def validate_broker_email(cls, v):
        return check_email(v, "broker_email")

    @validator("broker_signature_email")
    def validate_broker_signature_email(cls, v):
        return check_email(v, "broker_signature_email")
    
    @validator("insured_signature_email")
    def validate_insured_signature_email(cls, v):
        return check_email(v, "insured_signature_email")

class NewApplicationDTO(NewApplication, base.DTO):
    policies: list[pol.NewPolicyDTO]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]
    
class NewEndorsementDTO(base.DTO):
    # currently call calls come from Dais
    # in the near future, all calls will come from partners
    # long-term, some may not; so partner_uid is optional.
    uid: Optional[str]
    partner_uid: Optional[str]
    agency_uid: str
    is_endorsement: Optional[bool]
    is_cancellation: Optional[bool]
    policies: list[pol.NewPolicyDTO]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]
    custom_guid: Optional[str]


class PatchApplication(base.DTO):
    uid: str
    agency_uid: str
    broker_email: Optional[str]
    insured: Optional[insd.InsuredRequestDTO]
    carrier: Optional[carr.PatchCarrierDTO]
    intermediaries: Optional[list[inty.PatchIntermediaryDTO]]
    policies: Optional[list[pol.NewPolicy]]
    abandoned: Optional[bool]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]
    broker_signature_email: Optional[str]
    insured_signature_email: Optional[str]
    custom_guid: Optional[str]

    @validator("intermediaries")
    def validate_intermediary_numbering(cls, v):
        if v is None:
            return v
        if not v:
            return v
        
        return check_intermediary_numbering(v)
    
    @validator("broker_email")
    def validate_broker_email(cls, v):
        return check_email(v, "broker_email")
    
    @validator("broker_signature_email")
    def validate_broker_signature_email(cls, v):
        return check_email(v, "broker_signature_email")
    
    @validator("insured_signature_email")
    def validate_insured_signature_email(cls, v):
        return check_email(v, "insured_signature_email")

    def add_uid(self, uid: str):
        self.uid = uid
        return
    
class PatchApplicationStatus(base.DTO):
    uid: str
    status: str
    
class PatchApplicationDTO(PatchApplication, base.DTO):
    policies: Optional[list[pol.NewPolicyDTO]]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]


class ApplicationResponse(base.DTO):
    uid: Optional[str]
    partner_uid: Optional[str]
    agency_uid: Optional[str]
    broker_email: Optional[str]
    is_endorsement: Optional[bool]
    is_cancellation: Optional[bool]
    type: Optional[Literal["Commercial", "Personal"]]
    insured: Optional[insd.InsuredResponseDTO]
    carrier: Optional[carr.CarrierResponseDTO]
    intermediaries: Optional[list[inty.NumberedIntermediaryResponseDTO]]
    policies: Optional[list[pol.PolicyResponse]]
    fees: Optional[list[fee.ApplicationLevelFeeResponseDTO]]
    broker_signature_email: Optional[str]
    insured_signature_email: Optional[str]
    status: Optional[str]
    quotes: Optional[list[qt.QuoteResponseDTO]]
    abandoned: Optional[bool]
    custom_guid: Optional[str]

class ApplicationResponseDTO(ApplicationResponse, base.DTO):
    policies: Optional[list[pol.PolicyResponseDTO]]
    fees: Optional[list[fee.ApplicationLevelFeeResponseDTO]]

class Application(base.PavoBase):
    # TODO!! validate somewhere that every policy has a carrier
    # on either the policy level or (with carrier_same_as_application=True) the application level
    # I wish this could just be a rule like you'd have with a rules engine
    # maybe set it as a database trigger when either the application or the policy table is changed
    # if all else fails, we really could just change tacks and always store it at the policy level
    # it would be annoying though because the user is thinking of it differently; I don't like that
    uid: Optional[str]
    partner_uid: Optional[str]
    agency_uid: Optional[str]
    broker_email: Optional[str]
    is_endorsement: Optional[bool]
    is_cancellation: Optional[bool]
    type: Optional[Literal["Commercial", "Personal"]]
    insured: Optional[insd.Insured]
    carrier: Optional[carr.Carrier]
    intermediaries: Optional[list[inty.NumberedIntermediary]]
    policies: Optional[list[pol.Policy]]
    fees: Optional[list[fee.ApplicationLevelFee]]
    broker_signature_email: Optional[str]
    insured_signature_email: Optional[str]
    quotes: Optional[list[qt.Quote]]
    abandoned: Optional[bool]
    custom_guid: Optional[str]
    status: Optional[str]
    ga_short_name: Optional[str]
    ga_intermediary_uid: Optional[str]
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def __init__(self, **data):
        """
        This class is internal-only.
        So there is no harm in allowing its constructor to set private attributes.
        """
        super().__init__(**data)
        for private_attribute in ["new", "synced_with_db"]:
            if private_attribute in data:
                setattr(self, f"_{private_attribute}", data[private_attribute])
        return

    def to_dto(self) -> ApplicationResponseDTO:
        """Create a response DTO from an Application object."""
        d = self.dict()
        d["insured"] = self.insured.to_dto()
        if self.carrier:
            d["carrier"] = self.carrier.to_dto()
        if self.intermediaries:
            d["intermediaries"] = [
                intermediary.to_dto() for intermediary in self.intermediaries
            ]
        d["policies"] = [policy.to_dto() for policy in self.policies]
        if self.abandoned:
            d.pop("quotes", None)
        else:
            d["quotes"] = [quote.to_dto() for quote in self.quotes]
        return ApplicationResponseDTO(**d)

    @classmethod
    async def from_dto(cls, obj: Union[NewApplicationDTO, PatchApplicationDTO]):
        """Create an Application object from a request DTO."""
        if isinstance(obj, NewApplicationDTO):
            # verify the agent UID and snag the GA short name if there is one
            # it comes handy for grabbing credentials when we get the quote
            agency = await agcy.Agency.from_uid(obj.agency_uid)

            # populate a dictionary and create the object
            d = dict(obj)
            d["ga_short_name"] = agency.ga_short_name
            d["ga_intermediary_uid"] = agency.ga_intermediary_uid
            d["uid"] = f"app_{KsuidMs()}"
            d["insured"] = await insd.Insured.from_dto(obj.insured)
            if obj.carrier:
                d["carrier"] = await carr.Carrier.from_dto(obj.carrier)
            if obj.intermediaries:
                d["intermediaries"] = [
                    await inty.NumberedIntermediary.from_dto(this)
                    for this in obj.intermediaries
                ]
            d["policies"] = [await pol.Policy.from_dto(this) for this in obj.policies]
            if obj.fees:
                d["fees"] = [fee.ApplicationLevelFee(this) for this in obj.fees]
            d["status"] = "created"
            this = cls(**d)

            # tell all the children about their parent
            this.insured._parent = this
            if this.carrier:
                this.carrier._parent = this
            if this.intermediaries:
                for intermediary in this.intermediaries:
                    intermediary._parent = this
            for policy in this.policies:
                policy._parent = this
                policy.application_uid = this.uid
            this._new = True
            this._synced_with_db = False
        else:
            assert isinstance(
                obj, PatchApplicationDTO
            ), "application DTO should be POST or PATCH"
            assert (
                obj.uid is not None
            ), "must add uid before creating an Application object"

            agency = await agcy.Agency.from_uid(obj.agency_uid)

            # populate a dictionary and create the object
            d = {k: v for k, v in dict(obj).items() if v is not None}
            d["ga_short_name"] = agency.ga_short_name
            d["ga_intermediary_uid"] = agency.ga_intermediary_uid
            if obj.insured:
                d["insured"] = await insd.Insured.from_dto(obj.insured)
            if obj.carrier:
                d["carrier"] = await carr.Carrier.from_dto(obj.carrier)
            if obj.intermediaries:
                d["intermediaries"] = [
                    await inty.NumberedIntermediary.from_dto(this)
                    for this in obj.intermediaries
                ]
            if obj.policies:
                d["policies"] = [
                    await pol.Policy.from_dto(this) for this in obj.policies
                ]
            if obj.fees:
                d["fees"] = [fee.ApplicationLevelFee(this) for this in obj.fees]
            d["status"] = "created"
            this = cls(**d)

            # tell all the children about their parent
            if this.insured:
                this.insured._parent = this
            if this.carrier:
                this.carrier._parent = this
            if this.intermediaries:
                for intermediary in this.intermediaries:
                    intermediary._parent = this
            if this.policies:
                for policy in this.policies:
                    policy._parent = this
                    policy.application_uid = this.uid
            this._new = False
            this._synced_with_db = False
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        this = cls(uid=uid, new=False)
        this_record = await this.get_record()
        if this_record is None:
            # Handle the case when there is no matching record in the database.
            # You can raise an exception, return None, or provide a default record.
            raise ValueError(f"No record found for the application UID: {uid}")

        await this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new application.
        Saves the insured to the database if new and not already synced to the db.
        Does *not* save the carrier, per se, because it's simply saving a carrier uid.
        *Does* save the list of intermediaries.
        But that's not the intermediary details themselves (name; formerly address and contact info);
        it's just a pointer to which intermediaries are placed how on the application.
        """
        # Save insured first because we need it as a FK on application
        if self.insured:
            if self.insured.new and not self.insured.synced_with_db:
                await self.insured.save_to_db()
        record = self.to_record()
        for skip in ["ga_short_name", "ga_intermediary_uid", "is_endorsement", "is_cancellation"]:
            record.pop(skip, None)

        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "funnel", "application")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        # if self.insured:
        #     if self.insured.new and not self.insured.synced_with_db:
        #         await self.insured.save_to_db()
        if self.intermediaries:
            for this in self.intermediaries:
                await this.save_to_db()
        if self.policies:
            for policy in self.policies:
                await policy.save_to_db()
        if self.quotes:
            for quote in self.quotes:
                await quote.save_to_db_and_update_policy_quote_ids()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(
        self, update_intermediaries_list: bool = True, insert_new_policies: bool = True, insert_new_insured: bool = True
    ):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch application.
        **Does not update insured or carrier details in the database**;
        that should be left for patches to the individual resources.
        But the lists of intermediaries and policies are in separate tables,
        so those *are* handled here. (At least as currently conceived.)
        """
        record = self.to_record()
        for skip in ["ga_short_name", "ga_intermediary_uid"]:
            record.pop(skip, None)
        if insert_new_insured:
            if self.insured:
                await self.insured.save_to_db()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "application_uid", "funnel", "application")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        if update_intermediaries_list:
            # NOTE intermediaries is a numbered list.
            # if it's changed, we simply delete any records and reinsert them.
            await inty.delete_numbered_intermediaries(self.uid, "Application")
            if self.intermediaries:
                for this in self.intermediaries:
                    await this.save_to_db()
        if insert_new_policies:
            # NOTE here we only insert *new* policies.
            # *changing existing* policies should be left for patches to that endpoint.
            if self.policies:
                for policy in self.policies:
                    await policy.save_to_db()
        if self.quotes:
            for quote in self.quotes:
                await quote.save_to_db_and_update_policy_quote_ids()
        self._new = False
        self._synced_with_db = True
        return

    @classmethod
    async def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into an Application object.
        Does not set `_parent`, `_new` or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        # NOTE QUESTION not entirely sure when we'd use this
        translations = {"application_uid": "uid", "application_type": "type"}
        d = {translations.get(k, k): v for k, v in record.items()}
        d["insured"] = await insd.Insured.from_uid(record["insured_uid"])
        d["carrier"] = await carr.Carrier.from_uid(record["carrier_uid"])
        this = cls(**d)
        intermediary_records = await inty.get_numbered_records(
            record["application_uid"], level="Application"
        )
        if len(intermediary_records):
            this.intermediaries = [
                await inty.NumberedIntermediary.from_record(
                    intermediary_record, level="Application"
                )
                for intermediary_record in intermediary_records
            ]
        policy_records = await pol.get_policy_records(record["application_uid"])
        if len(policy_records):
            this.policies = [
                await pol.Policy.from_record(policy_record)
                for policy_record in policy_records
            ]
        quote_records = await qt.get_quote_records(record["application_uid"])
        if len(quote_records):
            this.quotes = [
                await qt.Quote.from_record(quote_record)
                for quote_record in quote_records
            ]

        # tell all the children about their parent
        this.insured._parent = this
        if this.carrier:
            this.carrier._parent = this
        if this.intermediaries:
            for intermediary in this.intermediaries:
                intermediary._parent = this
        if this.policies:
            for policy in this.policies:
                policy._parent = this
        if this.quotes:
            for quote in this.quotes:
                quote._parent = this
        this._new = None
        this._synced_with_db = None
        return this

    async def update_from_record(self, record: dict):
        """
        If you have an Application object, and a dictionary shaped like a database record,
        use this to update your Application object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {"application_uid": "uid", "application_type": "type"}
        d = {translations.get(k, k): v for k, v in record.items()}
        insured_uid = d.pop("insured_uid", None)
        if insured_uid:
            d["insured"] = await insd.Insured.from_uid(insured_uid)
        carrier_uid = d.pop("carrier_uid", None)
        if carrier_uid:
            d["carrier"] = await carr.Carrier.from_uid(carrier_uid)
        if d.get("fees", None):
            d["fees"] = [fee.ApplicationLevelFee(**this) for this in d["fees"]]
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)

        self.intermediaries = None
        intermediary_records = await inty.get_numbered_records(
            record["application_uid"], level="Application"
        )
        if len(intermediary_records):
            self.intermediaries = [
                await inty.NumberedIntermediary.from_record(
                    intermediary_record, level="Application"
                )
                for intermediary_record in intermediary_records
            ]
        self.policies = None
        policy_records = await pol.get_policy_records(record["application_uid"])
        if len(policy_records):
            self.policies = [
                await pol.Policy.from_record(policy_record)
                for policy_record in policy_records
            ]
        self.quotes = None
        quote_records = await qt.get_quote_records(record["application_uid"])
        if len(quote_records):
            self.quotes = [
                await qt.Quote.from_record(quote_record)
                for quote_record in quote_records
            ]

        # tell all the children about their parent
        self.insured._parent = self
        if self.carrier:
            self.carrier._parent = self
        if self.intermediaries:
            for intermediary in self.intermediaries:
                intermediary._parent = self
        if self.policies:
            for policy in self.policies:
                policy._parent = self
        if self.quotes:
            for quote in self.quotes:
                quote._parent = self
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        assert self.uid is not None, "must have application UID to populate from DB"
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select app.*
                        , ga.short_name as ga_short_name
                        , ga.intermediary_uid as ga_intermediary_uid
                    from funnel.application app
                        left join reference.agency agcy
                            on app.agency_uid = agcy.agency_uid
                        left join reference.general_agency ga
                            on agcy.ga_uid = ga.ga_uid
                    where app.application_uid = %(uid)s;
                    """,
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        # all the fields we need, split out. except fees; that's handled separately below.
        simple_fields = [
            "partner_uid", 
            "agency_uid", 
            "broker_email",
            "abandoned", 
            "broker_signature_email", 
            "insured_signature_email",
            "custom_guid", 
            "status",
            "is_endorsement",
            "is_cancellation",
        ]
        renamed_fields = {"uid": "application_uid", "type": "application_type"}
        # need_uids = ["insured", "carrier"]
        need_uids = ["insured", "carrier"]

        # build the record, and return it
        record = {field: getattr(self, field) for field in simple_fields}
        for k, v in renamed_fields.items():
            record[v] = getattr(self, k)
        # for field in need_uids:
        #     record[f"{field}_uid"] = getattr(self, field).uid
        for field in need_uids:
            field_value = getattr(self, field)
            if field_value is not None:
                record[f"{field}_uid"] = field_value.uid
            else:
                record[f"{field}_uid"] = None

        if record["insured_signature_email"] is None:
            record["insured_signature_email"] = self.insured.contact.email
        record["fees"] = fee.fees_to_record(self.fees)
        return record

    async def unrefresh_quotes(self):
        """
        Mark any quotes for this application as "not refreshed."
        For use then the application is patched.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    update funnel.quote
                    set refreshed = False
                    where application_uid = %(uid)s
                    """,
                    {"uid": self.uid},
                )
                await connection.commit()
        return

    def get_policy(self, policy_uid: str) -> Optional[pol.Policy]:
        if not self.policies:
            return None
        policies = {policy.uid: policy for policy in self.policies}
        return policies.get(policy_uid, None)

    def get_quote(self, quote_uid: str) -> Optional[qt.Quote]:
        if not self.policies:
            return None
        quotes = {quote.uid: quote for quote in self.quotes}
        return quotes.get(quote_uid, None)

    def get_intermediary(self, placement: int) -> Optional[inty.NumberedIntermediary]:
        if not self.intermediaries:
            return None
        these = {this.placement: this.intermediary for this in self.intermediaries}
        return these.get(placement, None)

    def get_fee(self, fee_type: fee.ApplicationLevelFeeType):
        if not self.fees:
            return None
        for each_fee in self.fees:
            if each_fee.type == fee_type:
                return each_fee.amount
        return None
    
    async def get_applications_by_agency(agency_uid, filter, offset, limit, count):
        search = f"%{filter.get('search', '')}%"
        if not filter.get('broker_email') == "hello@pavoinsure.com":
            broker_email = f"%{filter.get('broker_email', '')}%"
        else:
            broker_email = filter.get('broker_email', '')
        provider = f"%{filter.get('provider', '')}%"
        status = filter.get('status', '')
        
        query = """
                select app.application_uid
                , car.carrier_name
                , ins.insured_name
                , pro.provider_name
                , app.status
                , false as "insured_signed"
                , false as "broker_signed"
                , false as "loan_activated"
                , false as "intent_to_cancel"
                , string_agg(pol.lob_name, ', ') AS lobs
                , string_agg(pol.carrier_name, ', ') AS carriers 
            from funnel.application as app
            left join reference.carrier as car
                on app.carrier_uid = car.carrier_uid 
            left join reference.insured as ins
                on app.insured_uid = ins.insured_uid 
            left join funnel.quote as quo
                on app.application_uid = quo.application_uid and quo.accepted = true 
            left join reference.provider as pro
                on quo.provider_uid = pro.provider_uid
            left join (
                select p.policy_uid, p.application_uid, p.is_endorsement, l.lob_uid, l.lob_name, c.carrier_uid, c.carrier_name
                from reference.lob as l
                inner join funnel.policy as p
                    on l.lob_uid = p.lob_uid
                left join reference.carrier as c
                    on c.carrier_uid = p.carrier_uid
            ) as pol on app.application_uid = pol.application_uid
            where 1 = 1
            and (
                    (app.agency_uid = %s
                     and (app.broker_email ILIKE %s or (app.broker_email IS NULL and %s = '%%%%')
                     )
                ) or (
                    %s = 'hello@pavoinsure.com'
                )
            )
            and ins.insured_name ILIKE %s
            and (pro.provider_name ILIKE %s or (pro.provider_name IS NULL and %s = '%%%%'))
            and (app.status = %s OR %s = '')
            and (pol.is_endorsement = false or pol.is_endorsement IS NULL)
            and pol.policy_uid IS NOT NULL
            GROUP BY app.application_uid, car.carrier_name, ins.insured_name, pro.provider_name, app.status   
            ORDER BY app.created_at DESC
            LIMIT %s OFFSET %s
            """
        
        if count:
            new_query = "SELECT count(*) AS count FROM (" + query + ") AS count_query"
            query = new_query
        
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(query, (agency_uid, broker_email, broker_email, broker_email, search, provider, provider, status, status, limit, offset))
                    if count:
                        response = await cursor.fetchone()
                    else:
                        response = await cursor.fetchall()
                    return response
        except Exception as e:
            raise InternalException()
        
    async def get_application_by_quote(quote_uid):
        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    await cursor.execute(
                        """
                        select app.*
                        from funnel.application as app
                        left join funnel.quote as quo
                            on app.application_uid = quo.application_uid 
                        where quo.quote_uid = %s
                        limit 1
                        """
                        , (quote_uid, )
                    )
                        
                    return await cursor.fetchone()
        except Exception as e:
            raise InternalException()
        
    async def update_status(application_uid, status):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    update funnel.application
                    set status = %s
                    where application_uid = %s
                    """
                    , (status, application_uid)
                )
                await connection.commit()
        return

    async def delete_previous_data(self, start_time):
        # delete policies, quotes and quote_policies linked to application_uid 
        # that were created before start_time
        #agreement = await FinanceAgreement.get_agreement_by_applicationid(self.uid)
        #if (agreement):
        #    await cancel_invite(agreement["document_id"])

        try:
            dbUtil = await db.DatabaseUtil.create()
            async with dbUtil.pool.connection() as connection:
                async with connection.cursor(row_factory=dict_row) as cursor:
                    # add cursor to update finance_agreement for document_id that sets status to voided
                    #if (agreement):
                    #    await cursor.execute(
                    #        """
                    #        update finance_agreements
                    #        set status = 'voided'
                    #        where document_id = %s
                    #        """
                    #        , (agreement["document_id"],)
                    #    )
                    
                    await cursor.execute(
                        """
                        delete from funnel.policy 
                        where created_at < %s
                        and application_uid = %s
                        """
                        , (datetime.utcfromtimestamp(start_time),self.uid,)
                    )
                    await cursor.execute(
                        """
                        delete from funnel.quote 
                        where created_at < %s
                        and application_uid = %s
                        """
                        , (datetime.utcfromtimestamp(start_time),self.uid,)
                    )
                    await connection.commit()
        except Exception as e:
            raise InternalException()
    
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


async def mark_application_abandoned(uid):
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                "update funnel.application set abandoned = True where application_uid = %(uid)s;",
                {"uid": uid},
            )
            await connection.commit()
    return


def check_intermediary_numbering(
    intermediaries: Optional[list[inty.IntermediaryRequestDTO]],
) -> Optional[list[inty.IntermediaryRequestDTO]]:
    placements = sorted([intermediary.placement for intermediary in intermediaries])
    if placements == list(range(1, placements[-1] + 1)):
        return intermediaries
    else:
        raise ValueError(
            "multiple intermediaries should be numbered sequentially from 1"
        )
    
def check_email(
        v: str, field_name: str
    ) -> str:
        if v is None:
            return v
        v = v.lower()
        if not validate_email(v):
            raise ValueError("Invalid email address for field {field_name}")
        return v


# Takes an ApplicationResponseDTO, orders the quotes so that quotes by provider capital are always first. Rest of quote ordering doesnt matter for the time being.
def order_application_dto_quotes_by_provider_capital(
    application_dto: ApplicationResponseDTO,
) -> ApplicationResponseDTO:
    if not application_dto.quotes:
        return application_dto

    # If we find a quote from quote.proivder === "Capital Premium Financing"
    # Then make that quote first leaving rest of quotes in order.
    # If we don't find a quote from quote.proivder === "Capital Premium Financing"
    # Then leave quotes in order.
    quotes = application_dto.quotes
    capital_quote = None
    for quote in quotes:
        if quote.provider == "Capital Premium Financing":
            capital_quote = quote
            break
    if capital_quote:
        quotes.remove(capital_quote)
        quotes.insert(0, capital_quote)

    application_dto.quotes = quotes
    return application_dto


async def get_agency_uid_from_application_uid(application_uid: str) -> str:
    """
    Does a direct lookup for a single agency_uid from an application_uid.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cur:
            await cur.execute(
                """
                select agency_uid
                from funnel.application
                where application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            return await cur.fetchone()


async def get_agency_uid_for_application_uid(application_uid: str) -> str:
    """
    Does a direct lookup for a single agency_uid from an application_uid.
    """
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cur:
            await cur.execute(
                """
                select agency_uid
                from funnel.application
                where application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            result = await cur.fetchone()
            return result[0]


async def get_broker_email_for_application_uid(application_uid: str) -> str:
    agency_uid = await get_agency_uid_for_application_uid(application_uid)
    return await agcy.get_broker_email_for_agency_uid(agency_uid)


async def get_insured_uid_for_application_uid(application_uid: str) -> str:
    # get insured uid from self
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor() as cur:
            await cur.execute(
                """
                select insured_uid
                from funnel.application
                where application_uid = %(application_uid)s;
                """,
                {"application_uid": application_uid},
            )
            result = await cur.fetchone()
            return result[0]


async def get_insured_email_for_application_uid(application_uid: str) -> str:
    insured_uid = await get_insured_uid_for_application_uid(application_uid)
    return await insd.get_insured_email_for_insured_uid(insured_uid)
