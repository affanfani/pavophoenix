from typing import Literal, Optional, Any, Union
from pydantic import validator, PrivateAttr
from psycopg.rows import dict_row
from ksuid import KsuidMs

from app.utils import db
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

# NOTE originally had a BaseApplication
# but everything changed from one subclass to the next


class NewApplicationDTO(base.DTO):
    # currently call calls come from Dais
    # in the near future, all calls will come from partners
    # long-term, some may not; so partner_uid is optional.
    partner_uid: Optional[str]
    agency_uid: str
    type: Literal["Commercial", "Personal"]
    insured: insd.InsuredRequestDTO
    carrier: Optional[carr.CarrierRequestDTO]
    intermediaries: Optional[list[inty.NumberedIntermediaryRequestDTO]]
    policies: list[pol.NewPolicyDTO]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]

    @validator("intermediaries")
    def validate_intermediary_numbering(cls, v):
        return check_intermediary_numbering(v)


class PatchApplicationDTO(base.DTO):
    uid: Optional[str]
    # NOTE they cannot update the agency_uid, the partner_uid, the type, or the insured
    # that would be ridiculous
    # if they want to update an insured or a policy,
    # they send a patch request to that endpoint
    # they can however add new policies here
    # at least as we've conceived of this today
    carrier: Optional[carr.CarrierRequestDTO]
    intermediaries: Optional[list[inty.NumberedIntermediaryRequestDTO]]
    policies: Optional[list[pol.NewPolicyDTO]]
    abandoned: Optional[bool]
    fees: Optional[list[fee.ApplicationLevelFeeRequestDTO]]

    @validator("intermediaries")
    def validate_intermediary_numbering(cls, v):
        return check_intermediary_numbering(v)

    def add_uid(self, uid: str):
        self.uid = uid
        return


class ApplicationResponseDTO(base.DTO):
    uid: Optional[str]
    partner_uid: Optional[str]
    agency_uid: Optional[str]
    type: Optional[Literal["Commercial", "Personal"]]
    insured: Optional[insd.InsuredResponseDTO]
    carrier: Optional[carr.CarrierResponseDTO]
    intermediaries: Optional[list[inty.NumberedIntermediaryResponseDTO]]
    policies: Optional[list[pol.PolicyResponseDTO]]
    fees: Optional[list[fee.ApplicationLevelFeeResponseDTO]]
    quotes: Optional[list[qt.QuoteResponseDTO]]
    abandoned: Optional[bool]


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
    type: Optional[Literal["Commercial", "Personal"]]
    insured: Optional[insd.Insured]
    carrier: Optional[carr.Carrier]
    intermediaries: Optional[list[inty.NumberedIntermediary]]
    policies: Optional[list[pol.Policy]]
    fees: Optional[list[fee.ApplicationLevelFee]]
    quotes: Optional[list[qt.Quote]]
    abandoned: Optional[bool]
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

            # populate a dictionary and create the object
            d = {k: v for k, v in dict(obj).items() if v is not None}
            if obj.insured:
                d["insured"] = insd.Insured.from_dto(obj.insured)
            if obj.carrier:
                d["carrier"] = carr.Carrier.from_dto(obj.carrier)
            if obj.intermediaries:
                d["intermediaries"] = [
                    inty.NumberedIntermediary.from_dto(this)
                    for this in obj.intermediaries
                ]
            if obj.policies:
                d["policies"] = [
                    await pol.Policy.from_dto(this) for this in obj.policies
                ]
            if obj.fees:
                d["fees"] = [fee.ApplicationLevelFee(this) for this in obj.fees]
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
        But that's not the intermediary details themselves (name, address, contact info);
        it's just a pointer to which intermediaries are placed how on the application.
        """
        # Save insured first because we need it as a FK on application
        if self.insured:
            if self.insured.new and not self.insured.synced_with_db:
                await self.insured.save_to_db()
        record = self.to_record()
        for skip in ["ga_short_name", "ga_intermediary_uid"]:
            record.pop(skip, None)

        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "funnel", "application")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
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
        self, update_intermediaries_list: bool = True, insert_new_policies: bool = True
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
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "application_uid", "funnel", "application")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(query.as_string(cursor))
                await cursor.execute(query, record)
                await connection.commit()
        if update_intermediaries_list:
            # NOTE intermediaries is a numbered list.
            # if it's changed, we simply delete any records and reinsert them.
            await inty.delete_numbered_intermediaries(self.uid, "Application")
            if self.intermediaries:
                for this in self.intermediaries:
                    this.save_to_db()
        if insert_new_policies:
            # NOTE here we only insert *new* policies.
            # *changing existing* policies should be left for patches to that endpoint.
            if self.policies:
                for policy in self.policies:
                    policy.save_to_db()
        await self.unrefresh_quotes()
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
        simple_fields = ["partner_uid", "agency_uid", "abandoned"]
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


# # All response here can be the same.


#     # JONAH I have please_verify on the policy level only as a convenience for us
#     # so it's easy to say "I need this on the policy, shoot remember to tell the application, and from there remember to tell the quotes"
#     # so I took it out of the DTO. this is the joy of DTOs

#     # JONAH in fact I took out the rest of the private attributes altogether.
#     # haha maybe this is a dumb move but it seems like by definition if a DTO is for data transfer, it doesn't need anything private


# # JONAH I just didn't 100% follow the quoting part, and that's because there's a lot of complexity here.
# # I hope we can sync up; I know it'll help you to download my mental model a bit and ask a thousand questions.
# # the outgoing DTO to FinancePro... let's have a convention, maybe QuoteOutgoingRequestDTOFinancePro? I dunno.
# # and that can really just stay stupidly close to the XML
# # and then for responses to Dais, please see the documentation; I think we should follow that more or less.
# # ACTUALLY NO, *first* see the examples I sent to Dais. THEY ARE MORE UP TO DATE.

#     #  "SearchCode": SkipValue,  # application.agency.searchCode, ## for now we have no search code for Pavo
#     #         "contact.ContactName": application.agency.contact.name,
#     #         "Phone": application.agency.contact.phone,
#     #         "Fax": application.agency.contact.fax,
#     #         "Email": application.agency.contact.email,
#     #         "Address1": application.agency.addresses.business.address1,
#     #         "Address2": application.agency.addresses.business.address2,
#     #         "City": application.agency.addresses.business.city,
#     #         "State": application.agency.addresses.business.state.value,
#     #         "Zip": application.agency.addresses.business.zip,
#     #         "ExternalCompanyGuid": SkipValue,
#     #         "AddIfNotFound": True,


# # JONAH I see you use physical address. what's the significance of that? can it be added later if needed?


# class Agency(base.PavoBase):
#     name: str
#     search_code: Optional[str]
#     contact: contact.Contact
#     addresses: address.Addresses


# class Application(base.PavoBase):
#     agency: Agency
#     insured: insured.Insured

#     fees: list[fee.ApplicationLevelFee]
#     policies: list[policy.Policy]

#     @classmethod
#     def from_dict(cls, data: dict):
#         agency = Agency.from_dict(data["agency"])
#         insured = insured.Insured.from_dict(
#             data["insured"]
#         )  # JONAH I may have broken this
#         application_type = data["type"]
#         fees = [fee.ApplicationLevelFee.from_dict(f) for f in data["fees"]]
#         policies = [policy.Policy.from_dict(p) for p in data["policies"]]

#         return cls(agency, insured, application_type, fees, policies)

#     def to_dict(self):
#         return {
#             "agency": self.agency.to_dict(),
#             "insured": self.insured.to_dict(),
#             "type": self.type,
#             "fees": [fee.to_dict() for fee in self.fees],
#             "policies": [policy.to_dict() for policy in self.policies],
#         }


# MOCK_ADDRESS = address.Address(
#     address1="123 Main St",
#     city="Anytown",
#     state=address.GeoState.NY,
#     zip="12345",
# )


# def map_new_application_request_dto_to_application(
#     request_dto: NewApplicationRequestDTO,
# ) -> Application:
#     # Convert Agency
#     agency_dto = request_dto.agency
#     agency = Agency(  # TODO do this from data from database.
#         # agency_dto.name,
#         # agency_dto.search_code,
#         # agency_dto.contact,
#         # agency_dto.addresses,
#         # Mock for now
#         name="Agency Name",
#         search_code="Agency Search Code",
#         contact=contact.Contact(
#             name="Agency contact.Contact Name",
#             phone="223 4567 2890",
#             fax="223 4678 2910",
#             email="test@test.com",
#         ),
#         addresses=address.Addresses(
#             business=MOCK_ADDRESS,
#         ),
#     )

#     # Convert Insured
#     insured_dto = request_dto.insured
#     insured = insured.Insured(
#         # insured_dto.name,
#         # insured_dto.search_code,
#         # insured_dto.contact,
#         # insured_dto.addresses,
#         # insured_dto.dba,
#         name="Insured Name",
#         search_code="Insured Search Code",
#         contact=contact.Contact(
#             name="Insured contact.Contact Name",
#             phone="223 4567 2890",
#             fax="223 4678 2910",
#             email="test@test.com",
#         ),
#         addresses=address.InsuredAddresses(
#             business=MOCK_ADDRESS,
#             riskMatchesBusinessAddress=True,
#         ),
#         dba="Insured DBA",
#     )
#     applicationCarrier = Carrier(**dict(request_dto.carrier))

#     # Convert Policies
#     policies = []
#     for policy_dto in request_dto.policies:
#         carrier_dto = policy_dto.carrier
#         carrier = None

#         if not carrier_dto:
#             carrier = applicationCarrier
#         else:
#             carrier = Carrier(**dict(carrier_dto))

#         intermediaries = []
#         if request_dto.intermediaries:
#             for inter in request_dto.intermediaries:
#                 intermediary = internal_intermediary.IntermediaryRequestDTO(**dict(inter))
#                 intermediaries.append(intermediary)

#         policy = policy.Policy(
#             carrier=carrier,
#             intermediaries=intermediaries,
#             lob=policy_dto.lob,
#             inceptionDate=policy_dto.inceptionDate,
#             expirationDate=policy_dto.expirationDate,
#             policyTerm=policy_dto.policyTerm,
#             premium=policy_dto.premium,
#         )
#         policies.append(policy)
#     # SUb this in to be database read. TODO need to figure out where this will come from.
#     # New list of application fees
#     # placeholderfee =   type: fee.ApplicationLevelFeeType
#     # amount: Optional[decimal.Decimal] = 0

#     fees = [
#         fee.ApplicationLevelFee(type=fee.ApplicationLevelFeeType.SETUP_FEE, amount=0),
#         # fee.PolicyLevelFee(type=fee.PolicyLevelFeeType.BROKER_FEE, amount=0),
#     ]

#     # Create Application instance
#     application = Application(
#         agency=agency,
#         type=request_dto.type,
#         insured=insured,
#         request_dto=request_dto.type,
#         fees=fees,
#         policies=policies,
#         carrier=carrier,
#     )

#     return application


# class PatchApplicationDTO(base.DTO):
#     uid: str
#     # disallowing changes to the partner and agency for now
#     carrier: Optional[carrier.RequestCarrier]
#     intermediaries: Optional[list[intermediary.RequestIntermediary]]
#     policies: Optional[list[policy.NewPolicy]]
#     abandoned: Optional[bool]
#     _agency: Optional[str] = PrivateAttr()
#     _type: Optional[str] = PrivateAttr()
#     _insured: Optional[insured.insured.InsuredRequestDTO] = PrivateAttr()
#     _partner: Optional[str] = PrivateAttr()
#     _partner_uid: Optional[str] = PrivateAttr()
#     _ga: Optional[str] = PrivateAttr()
#     _pleaseVerify: Optional[dict] = PrivateAttr()

#     def __init__(self, **data):
#         async with db.pool.connection() as conn:
#             async with conn.cursor(row_factory=dict_row) as cur:
#                 existing_record = await cur.execute(
#                     """
#                     select app.*
#                         , ag.agency_uid
#                         , p.partner_name
#                     from funnel.application app
#                         left join reference.agency ag
#                             on app.agency_uid = ag.agency_uid
#                         left join reference.partner p
#                             on app.partner_uid = p.partner_uid
#                     where app.application_uid = %(uid)s;
#                     """,
#                     {"uid": data["uid"]},
#                 ).fetchone()
#                 if not existing_record:
#                     raise ValueError(f"application '{self.uid}' does not exist")

#                 self._ga = existing_record["agency_uid"]
#                 self._partner = existing_record["partner_name"]
#                 self._partner_uid = existing_record["partner_uid"]
#                 self._pleaseVerify = existing_record["please_verify"]
#                 self._agency = existing_record["agency_uid"]
#                 self._type = existing_record["application_type"]
#                 self._insured = insured.insured.InsuredRequestDTO(
#                     uid=existing_record["insured_uid"]
#                 )
#                 if "insured" in data:
#                     raise ValueError(
#                         "to update insured data for this application, "
#                         f"send a PATCH request to /insured/{existing_record['insured_uid']}"
#                     )

#                 if "policies" in data:
#                     if any(p.get("uid", None) for p in data["policies"]):
#                         raise ValueError(
#                             "one or more policies includes a UID. "
#                             "to update details for an existing policy, "
#                             "send a PATCH request to /policy/{uid}"
#                         )

#                     for p in data["policies"]:
#                         p["application_uid"] = self.uid
#                         p["has_ga"] = self.ga is not None
#         super().__init__(**data)
#         async with db.pool.connection() as conn:
#             async with conn.cursor(row_factory=dict_row) as cur:
#                 # NOTE any new policies are added to the database in super().__init__(**data)
#                 # NOTE if they're trying to change details on a carrier or intermediary,
#                 # just ignore them; I'm not even bothering to send an error there.
#                 # they can of course change *which* carrier or intermediary they use.
#                 if self.carrier:
#                     # NOTE not making a way to remove a carrier from the application altogether
#                     if self.carrier.uid != existing_record["carrier_uid"]:
#                         await cur.execute(
#                             """
#                             update funnel.application
#                             set carrier_uid = %(carrier_uid)s
#                             where application_uid = %(uid)s;
#                             """,
#                             {"carrier_uid": self.carrier.uid, "uid": self.uid},
#                         )
#                         await conn.commit()
#                 if self.intermediaries:
#                     if not len(self.intermediaries):
#                         await cur.execute(
#                             """
#                             delete from funnel.application_intermediary
#                             where application_uid = %(uid)s;
#                             """,
#                             {"uid": self.uid},
#                         )
#                         await conn.commit()

#                     if any(p.carrierSameAsApplication for p in self.policies):
#                         # oops! carrier is not specified for one or more policies.
#                         # roll back all records (postgres cascade delete)
#                         # and make the caller re-submit the application.
#                         await cur.execute(
#                             """
#                             delete from funnel.application
#                             where application_uid = %(uid)s;
#                             """,
#                             {"uid": self.uid},
#                         )
#                         await conn.commit()
#                         raise ValueError(
#                             "if carrier is not specified at the application level, "
#                             "it must be specified for each policy. "
#                             "please resubmit."
#                         )
#                 # TODO need to add policies in here.
#                 # this is critical, but really want to wait to do this until refactoring.
#                 # see very temporary workaround in ResponseApplication.create_response()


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
