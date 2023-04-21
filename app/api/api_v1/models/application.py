# NOTE application classes might be refactored in the future
# to include a BaseApplication superclass
# but currently most if not all fields vary slightly from one class to the next
from datetime import date
import decimal
from typing import List, Literal, Optional

from pydantic import PrivateAttr
from app.utils import address
from app.utils.address import Address, GeoState, InsuredAddresses

from app.utils.io import PavoBase
from app.utils.models import (
    ApplicationLevelFee,
    ApplicationLevelFeeType,
    BaseInsured,
    Contact,
    NewPolicy,
    PolicyLevelFee,
    PolicyLevelFeeType,
    ReachableContact,
    RequestCarrier,
    RequestInsured,
    RequestIntermediary,
)


class NewApplication(PavoBase):
    partner: Optional[str]  # we may have some free-floating agencies later
    agency: str
    type: Literal["Commercial", "Personal"]
    insured: RequestInsured
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    policies: list[NewPolicy]
    _uid: Optional[str] = PrivateAttr()
    _partner_uid: Optional[str] = PrivateAttr()
    _ga: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[dict] = PrivateAttr()

    @property
    def uid(self):
        return self._uid

    @property
    def partner_uid(self):
        return self._partner_uid

    @property
    def ga(self):
        return self._ga

    @property
    def pleaseVerify(self):
        return self._pleaseVerify


class AddressResponseDTO(PavoBase):
    uid: str
    street: str
    city: str
    state: str
    zip: str


# All response here can be the same.

# We are doing things in line and then will refactor them out.
# {
#     "partner": "part_2NhNBJJgGFaYPEWXkpLOM1U2xiy",
#     "agency": "agcy_2NkivulRIAIdbNqOdEZlyv9kFtP",
#     "type": "Commercial",
#     "insured": {
#         "name": "Sherman Dentistry",
#         "dba": "The Office from Finding Nemo",
#         "addresses": {
#             "business": {
#                 "address1": "42 Wallaby Way",
#                 "address2": "Suite 200",
#                 "city": "Sydney",
#                 "state": "FL",
#                 "zip": "33587"
#             },
#             "riskMatchesBusinessAddress": true
#         },
#         "contact": {
#             "name": "Philip Sherman",
#             "phone": "(202) 555-1212",
#             "email": "p.sherman@42wallabyway.com"
#         },
#         "uid": "insd_2NvCxe1ziQN5iXsdc0U3rNZ8niT"
#     },
#     "carrier": {
#         "name": "The Hartford",
#         "naicCode": "19682",
#         "addresses": {
#             "business": {
#                 "address1": "One Hartford Plaza",
#                 "city": "Hartford",
#                 "state": "CT",
#                 "zip": "06155"
#             }
#         },
#         "uid": "car_2NhP8pD3AKhJ6ER6bP4LftRtfmB"
#     },
#     "intermediaries": [
#         {
#             "uid": "int_2NhP8pFQsaI5aLnHbrPrpjgREly",
#             "name": "Amwins Los Angeles",
#             "addresses": {
#                 "business": {
#                     "address1": "725 South Figueroa Street",
#                     "address2": "Suite 1900",
#                     "city": "Los Angeles",
#                     "state": "CA",
#                     "zip": "90017"
#                 }
#             },
#             "contact": {
#                 "name": "Philip Sherman",
#                 "phone": "(202) 555-1212",
#                 "email": "p.sherman@42wallabyway.com"
#             }
#         }
#     ],
#     "policies": [
#         {
#             "carrierSameAsApplication": true,
#             "policyNumber": "TBD",
#             "lob": "BOP",
#             "intermediariesSameAsApplication": true,
#             "inceptionDate": "2023-05-01",
#             "expirationDate": "2024-05-01",
#             "policyTermUnit": "months",
#             "policyTerm": 12,
#             "premium": 12000,
#             "fees": [
#                 {
#                     "type": "Policy Fee",
#                     "amount": 20
#                 }
#             ],
#             "customGuid": "17fe553b-8a50-4751-afd4-bd79b83664cd"
#         }
#     ]
# }


class InsuredRequestDto(BaseInsured):
    #    TODO check if we need to enforce these for the request.
    pass


class InsuredResponseDto(BaseInsured):
    uid: str


class CarrierRequestDTO(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    naicCode: Optional[str]
    address: Optional[Address]


class CarrierResponseDTO(PavoBase):
    uid: str
    name: str
    naicCode: Optional[str]  # not making naicCode required for now
    # address: Address TODO make full address again at some stage.
    address: AddressResponseDTO


class IntermediaryRequestDTO(PavoBase):
    """If UID is not supplied, name and address are required."""

    uid: Optional[str]
    name: Optional[str]
    address: Optional[Address]
    contact: Optional[Contact]
    placement: Optional[int] = 1  # numbering starts from the agent


class IntermediaryResponseDTO(PavoBase):
    uid: str
    name: str
    address: AddressResponseDTO
    contact: Optional[Contact]
    placement: Optional[int]  # skip


class BasePolicyDTO(PavoBase):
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
    _defaults: Optional[dict] = PrivateAttr()
    _application_uid: Optional[str] = PrivateAttr()
    _has_ga: Optional[bool] = PrivateAttr()
    _lob_uid: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[list[str]] = PrivateAttr()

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


class PolicyResponseDTO(BasePolicyDTO):
    uid: str
    carrier: Optional[CarrierResponseDTO]
    intermediaries: Optional[list[IntermediaryResponseDTO]]
    fees: Optional[list[PolicyLevelFee]]


class Carrier(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    naicCode: Optional[str]
    address: Optional[address.Address]


class NewApplicationResponseDTO(PavoBase):
    # keeping uid for response.
    uid: str
    # notice that we are adding "_uid" to the end there. make this change throughout.
    # also for all DTOs remember to alias them with camelCase
    # and for acronyms like UID we'll make it all uppercase, not like partnerUid
    partner_uid: Optional[
        str
    ]  # in today's code, this is the partner *name*. we want it to be the partner *uid*, throughout the application classes. STILL OPTIONAL.
    agency_uid: str  # as before this is the UID. required.
    type: Literal["Commercial", "Personal"]
    # likely, as long as Edin doesn't veto, change insured to insured_uid
    # and then make a whole new call as part of the process: POST /insured
    # this would need to be added to the docs and to the Dais sample flows
    # and it would happen earlier in the application flow
    insured: InsuredResponseDto
    carrier: Optional[CarrierResponseDTO]
    intermediaries: Optional[list[IntermediaryResponseDTO]]
    policies: list[PolicyResponseDTO]
    abandoned: Optional[bool]
    verified: bool
    pleaseVerify: Optional[dict]  # we changed this to snake case, alias to camel

    # @property
    # def uid(self):
    #     return self._uid

    # @property
    # def partner_uid(self):
    #     return self._partner_uid

    # @property
    # def ga(self):
    #     return self._ga

    # @property
    # def pleaseVerify(self):
    #     return self._pleaseVerify


class GeneralAgencyResponseDTO(PavoBase):
    uid: str
    name: str
    address: AddressResponseDTO
    phone: str
    email: str


class PleaseVerifyResponseDTO(PavoBase):
    uid: str
    type: str
    value: str


class NewApplicationRequestDTO(PavoBase):
    partner: Optional[
        str
    ]  # this is just the partner name, we may have some free-floating agencies later
    agency: str  # Agency name
    type: Literal["Commercial", "Personal"]
    insured: InsuredRequestDto
    carrier: Optional[CarrierRequestDTO]
    intermediaries: Optional[list[RequestIntermediary]]
    policies: list[NewPolicy]


class PolicyHolderResponseDTO(PavoBase):
    uid: str
    name: str
    address: AddressResponseDTO
    phone: str
    email: str


class QuoteResponseDTO(PavoBase):
    uid: str
    quote_number: str
    effective_date: str
    expiration_date: str
    quote_type: str
    quote_status: str
    policy_holder: PolicyHolderResponseDTO
    insured: InsuredResponseDto
    carrier: CarrierResponseDTO
    intermediaries: List[IntermediaryResponseDTO]
    general_agency: GeneralAgencyResponseDTO
    please_verify: List[PleaseVerifyResponseDTO]

    #  "SearchCode": SkipValue,  # application.agency.searchCode, ## for now we have no search code for Pavo
    #         "ContactName": application.agency.contact.name,
    #         "Phone": application.agency.contact.phone,
    #         "Fax": application.agency.contact.fax,
    #         "Email": application.agency.contact.email,
    #         "Address1": application.agency.addresses.business.address1,
    #         "Address2": application.agency.addresses.business.address2,
    #         "City": application.agency.addresses.business.city,
    #         "State": application.agency.addresses.business.state.value,
    #         "Zip": application.agency.addresses.business.zip,
    #         "ExternalCompanyGuid": SkipValue,
    #         "AddIfNotFound": True,


class AgencyAddresses(PavoBase):
    business: Address
    mailing: Optional[Address]
    physical: Optional[Address]


class Agency(PavoBase):
    name: str
    search_code: Optional[str]
    contact: Contact
    addresses: AgencyAddresses


class Application(PavoBase):
    agency: Agency
    insured: Insured
    type: str
    fees: list[ApplicationLevelFee]
    policies: list[Policy]

    @classmethod
    def from_dict(cls, data: dict):
        agency = Agency.from_dict(data["agency"])
        insured = Insured.from_dict(data["insured"])
        application_type = data["type"]
        fees = [ApplicationLevelFee.from_dict(f) for f in data["fees"]]
        policies = [Policy.from_dict(p) for p in data["policies"]]

        return cls(agency, insured, application_type, fees, policies)

    def to_dict(self):
        return {
            "agency": self.agency.to_dict(),
            "insured": self.insured.to_dict(),
            "type": self.type,
            "fees": [fee.to_dict() for fee in self.fees],
            "policies": [policy.to_dict() for policy in self.policies],
        }


MOCK_ADDRESS = Address(
    address1="123 Main St",
    city="Anytown",
    state=GeoState.NY,
    zip="12345",
)


def map_new_application_request_dto_to_application(
    request_dto: NewApplicationRequestDTO,
) -> Application:
    # Convert Agency
    agency_dto = request_dto.agency
    agency = Agency(  # TODO do this from data from database.
        # agency_dto.name,
        # agency_dto.search_code,
        # agency_dto.contact,
        # agency_dto.addresses,
        # Mock for now
        name="Agency Name",
        search_code="Agency Search Code",
        contact=Contact(
            name="Agency Contact Name",
            phone="223 4567 2890",
            fax="223 4678 2910",
            email="test@test.com",
        ),
        addresses=AgencyAddresses(
            business=MOCK_ADDRESS,
        ),
    )

    # Convert Insured
    insured_dto = request_dto.insured
    insured = Insured(
        # insured_dto.name,
        # insured_dto.search_code,
        # insured_dto.contact,
        # insured_dto.addresses,
        # insured_dto.dba,
        name="Insured Name",
        search_code="Insured Search Code",
        contact=Contact(
            name="Insured Contact Name",
            phone="223 4567 2890",
            fax="223 4678 2910",
            email="test@test.com",
        ),
        addresses=InsuredAddresses(
            business=MOCK_ADDRESS,
            riskMatchesBusinessAddress=True,
        ),
        dba="Insured DBA",
    )
    applicationCarrier = Carrier(**dict(request_dto.carrier))

    # Convert Policies
    policies = []
    for policy_dto in request_dto.policies:
        carrier_dto = policy_dto.carrier
        carrier = None

        if not carrier_dto:
            carrier = applicationCarrier
        else:
            carrier = Carrier(**dict(carrier_dto))

        intermediaries = []
        if request_dto.intermediaries:
            for inter in request_dto.intermediaries:
                intermediary = IntermediaryRequestDTO(**dict(inter))
                intermediaries.append(intermediary)

        policy = Policy(
            carrier=carrier,
            intermediaries=intermediaries,
            lob=policy_dto.lob,
            inceptionDate=policy_dto.inceptionDate,
            expirationDate=policy_dto.expirationDate,
            policyTerm=policy_dto.policyTerm,
            premium=policy_dto.premium,
        )
        policies.append(policy)
    # SUb this in to be database read. TODO need to figure out where this will come from.
    # New list of application fees
    # placeholderfee =   type: ApplicationLevelFeeType
    # amount: Optional[decimal.Decimal] = 0

    fees = [
        ApplicationLevelFee(type=ApplicationLevelFeeType.SETUP_FEE, amount=0),
        # PolicyLevelFee(type=PolicyLevelFeeType.BPOKER_FEE, amount=0),
    ]

    # Create Application instance
    application = Application(
        agency=agency,
        type=request_dto.type,
        insured=insured,
        request_dto=request_dto.type,
        fees=fees,
        policies=policies,
        carrier=carrier,
    )

    return application


class PatchApplication(PavoBase):
    uid: str
    # disallowing changes to the partner and agency for now
    carrier: Optional[RequestCarrier]
    intermediaries: Optional[list[RequestIntermediary]]
    policies: Optional[list[NewPolicy]]
    abandoned: Optional[bool]
    _agency: Optional[str] = PrivateAttr()
    _type: Optional[str] = PrivateAttr()
    _insured: Optional[RequestInsured] = PrivateAttr()
    _partner: Optional[str] = PrivateAttr()
    _partner_uid: Optional[str] = PrivateAttr()
    _ga: Optional[str] = PrivateAttr()
    _pleaseVerify: Optional[dict] = PrivateAttr()

    def __init__(self, **data):
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                existing_record = cur.execute(
                    """
                    select app.*
                        , ag.agency_uid
                        , p.partner_name
                    from funnel.application app
                        left join reference.agency ag
                            on app.agency_uid = ag.agency_uid
                        left join reference.partner p
                            on app.partner_uid = p.partner_uid
                    where app.application_uid = %(uid)s;
                    """,
                    {"uid": data["uid"]},
                ).fetchone()
                if not existing_record:
                    raise ValueError(f"application '{self.uid}' does not exist")

                self._ga = existing_record["agency_uid"]
                self._partner = existing_record["partner_name"]
                self._partner_uid = existing_record["partner_uid"]
                self._pleaseVerify = existing_record["please_verify"]
                self._agency = existing_record["agency_uid"]
                self._type = existing_record["application_type"]
                self._insured = RequestInsured(uid=existing_record["insured_uid"])
                if "insured" in data:
                    raise ValueError(
                        "to update insured data for this application, "
                        f"send a PATCH request to /insured/{existing_record['insured_uid']}"
                    )

                if "policies" in data:
                    if any(p.get("uid", None) for p in data["policies"]):
                        raise ValueError(
                            "one or more policies includes a UID. "
                            "to update details for an existing policy, "
                            "send a PATCH request to /policy/{uid}"
                        )

                    for p in data["policies"]:
                        p["application_uid"] = self.uid
                        p["has_ga"] = self.ga is not None
        super().__init__(**data)
        with db.pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                # NOTE any new policies are added to the database in super().__init__(**data)
                # NOTE if they're trying to change details on a carrier or intermediary,
                # just ignore them; I'm not even bothering to send an error there.
                # they can of course change *which* carrier or intermediary they use.
                if self.carrier:
                    # NOTE not making a way to remove a carrier from the application altogether
                    if self.carrier.uid != existing_record["carrier_uid"]:
                        cur.execute(
                            """
                            update funnel.application
                            set carrier_uid = %(carrier_uid)s
                            where application_uid = %(uid)s;
                            """,
                            {"carrier_uid": self.carrier.uid, "uid": self.uid},
                        )
                if self.intermediaries:
                    if not len(self.intermediaries):
                        cur.execute(
                            """
                            delete from funnel.application_intermediary
                            where application_uid = %(uid)s;
                            """,
                            {"uid": self.uid},
                        )

                    if any(p.carrierSameAsApplication for p in self.policies):
                        # oops! carrier is not specified for one or more policies.
                        # roll back all records (postgres cascade delete)
                        # and make the caller re-submit the application.
                        cur.execute(
                            """
                            delete from funnel.application
                            where application_uid = %(uid)s;
                            """,
                            {"uid": self.uid},
                        )
                        raise ValueError(
                            "if carrier is not specified at the application level, "
                            "it must be specified for each policy. "
                            "please resubmit."
                        )
                # TODO need to add policies in here.
                # this is critical, but really want to wait to do this until refactoring.
                # see very temporary workaround in ResponseApplication.create_response()

    @property
    def partner(self):
        return self._partner

    @property
    def partner_uid(self):
        return self._partner_uid

    @property
    def ga(self):
        return self._ga

    @property
    def pleaseVerify(self):
        return self._pleaseVerify

    @property
    def agency(self):
        return self._agency

    @property
    def type(self):
        return self._type

    @property
    def insured(self):
        return self._insured


class ResponseApplication(PavoBase):
    # keeping uid for response.
    uid: str
    # notice that we are adding "_uid" to the end there. make this change throughout.
    # also for all DTOs remember to alias them with camelCase
    # and for acronyms like UID we'll make it all uppercase, not like partnerUid
    partner_uid: Optional[
        str
    ]  # in today's code, this is the partner *name*. we want it to be the partner *uid*, throughout the application classes. STILL OPTIONAL.
    agency_uid: str  # as before this is the UID. required.
    type: Literal["Commercial", "Personal"]
    # likely, as long as Edin doesn't veto, change insured to insured_uid
    # and then make a whole new call as part of the process: POST /insured
    # this would need to be added to the docs and to the Dais sample flows
    # and it would happen earlier in the application flow
    insured: ResponseInsured
    carrier: Optional[ResponseCarrier]
    intermediaries: Optional[list[ResponseIntermediary]]
    policies: list[ResponsePolicy]
    abandoned: Optional[bool]
    verified: bool
    pleaseVerify: Optional[dict]  # we changed this to snake case, alias to camel
    # TODO asdf add quotes!

    @classmethod
    def create_response(cls, obj):
        d = obj.dict()
        d["uid"] = obj.uid
        d["partner"] = obj.partner
        d["partner_uid"] = obj.partner_uid
        d["ga"] = obj.ga
        d["verified"] = not any(len(v) for v in (obj.pleaseVerify or {}).values())
        d["pleaseVerify"] = obj.pleaseVerify
        d["agency"] = obj.agency
        d["type"] = obj.type
        d["insured"] = obj.insured
        # TODO do we want to keep these carrier and intermediary blocks?
        # are they needed?
        if obj.carrier:
            d["carrier"] = ResponseCarrier(**obj.carrier.dict())
        if obj.intermediaries:
            d["intermediaries"] = [
                ResponseIntermediary(**intermediary.dict())
                for intermediary in obj.intermediaries
            ]
        d["policies"] = [
            # TODO the "or" should not be possible here!
            # fix this as we refactor
            ResponsePolicy.create_response(policy)
            for policy in (obj.policies or [])
        ]
        response = cls(**d)
        return response
