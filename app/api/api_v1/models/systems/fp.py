# TODO this file should actually be moved inside a `providers` directory
# for some reason I couldn't get the imports to work
from typing import Optional, Any, Literal
import decimal, re
from datetime import datetime, date
from copy import deepcopy
from lxml import etree
from zeep import xsd, helpers, Plugin, AsyncClient
from psycopg.rows import dict_row
from app.utils import io, db
from .. import base, application as appl, quote, quote_parameters as qp, agency as agcy


class NotFoundError(Exception):
    """
    Custom exception raised when an item is not found in the database, and it should be.
    """

    pass


class Base(base.PavoBase):
    def for_xml(self):
        # loosely inspired by base.PavoBase.to_record() and pydantic.BaseModel.dict()
        # meant to be used recursively over a sprawling nested object
        # NOTE to use it, all you need to do is populate the list under def required(self)
        # with the keys that zeep says cannot be skipped
        d = dict(self)
        # remove any empty values, and loop through lists
        for k, v in d.items():
            if v is None:
                d.pop(k)
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, Base):
                        item = item.for_xml()
        # add them back in as SkipValue if required
        for r in self.required:
            if not d.get(r, None):
                d[r] = xsd.SkipValue

    @property
    def required(self):
        return []

    def to_provider_dto(self, application: Optional[appl.InternalApplication]) -> Any:
        if not application:
            # TODO of course implement appl.InternalApplication.from_uid()
            application = appl.InternalApplication.from_uid(self.application_uid)


class LoginDTO(Base):
    FirstName: Optional[str]
    LastName: Optional[str]
    Email: Optional[str]
    Phone: Optional[str]
    LoginName: Optional[str]
    LoginPassword: Optional[str]
    UserID: Optional[int]

    @property
    def required(self):
        return ["UserID"]


class AuthHeaderDTO(Base):
    Key: Optional[str]
    Login: Optional[LoginDTO]
    SiteID: Optional[int]
    LogImport: Optional[bool] = True

    @classmethod
    def from_quote(cls, q: quote.Quote):
        # TODO PSEUDOCODE, should work if you code get_parameters in params.py
        # and if io.get_function works correctly
        get_credentials_dict_function = io.get_function(
            f"{q.parameters.provider_short_name}.get_credentials_dict", leading_dots=2
        )
        credentials_dict = get_credentials_dict_function(q)
        return cls(**credentials_dict)

    @property
    def required(self):
        return ["SiteID", "LogImport"]


class BaseCompanyDTO(Base):
    TerritoryID: Optional[int]
    Name: Optional[str]
    SearchCode: Optional[str]
    ContactName: Optional[str]
    Phone: Optional[str]
    Fax: Optional[str]
    Email: Optional[str]
    Address1: Optional[str]
    Address2: Optional[str]
    City: Optional[str]
    State: Optional[str]
    Zip: Optional[str]
    Country: Optional[str] = "US"
    ExternalCompanyGuid: Optional[str]  # guid in the docs

    @property
    def required(self):
        return [
            "SearchCode",  # not listed in the docs as required
            "TerritoryID",
            "ExternalCompanyGuid",
        ]


class AgencyDTO(BaseCompanyDTO):
    AddIfNotFound: Optional[bool] = True
    OwnerSearchCode: Optional[str]

    @classmethod
    async def from_agency(cls, obj: agcy.Agency, provider_short_name: str):
        d = {
            "Name": obj.name,
            "SearchCode": await cls.get_search_code(obj.uid, provider_short_name),
            "ContactName": obj.contact.name,
            "Phone": obj.contact.phone,
            "Fax": obj.contact.fax,
            "Email": obj.contact.email,
            "Address1": obj.addresses.business.address1,
            "Address2": obj.addresses.business.address2,
            "City": obj.addresses.business.city,
            "State": obj.addresses.business.state,
            "Zip": obj.addresses.business.zip,
            # TODO!! not sure FinancePro will take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # which may mean they have to be RFC-4122
            "ExternalCompanyGuid": obj.uid,
        }
        if obj.ga_uid:
            d["OwnerSearchCode"] = BaseIntermediaryDTO.get_search_code(
                obj.ga_intermediary_uid, provider_short_name
            )
        return cls(**d)

    @classmethod
    async def get_search_code(cls, agency_uid: str, provider_short_name: str):
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                record = cursor.execute(
                    """
                    select *
                    from mapping.provider_agency pa
                        join reference.provider p
                            on pa.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pa.agency_uid = %(agency_uid)s;
                    """,
                    {
                        "agency_uid": agency_uid,
                        "provider_short_name": provider_short_name,
                    },
                ).fetchone()
                if not record:
                    raise NotFoundError(
                        f"no SearchCode found for agency '{agency_uid}' "
                        f"and provider '{provider_short_name}'"
                    )
                credentials = record["agency_creds"]
                assert isinstance(
                    credentials, dict
                ), "agency credentials should be a dictionary"
                assert (
                    "SearchCode" in credentials
                ), "agency credentials dictionary should have a SearchCode key"
                return credentials["SearchCode"]

    @property
    def required(self):
        result = super().required
        result.append("AddIfNotFound")
        return result


class BaseIntermediaryDTO(BaseCompanyDTO):
    @classmethod
    async def from_uid(cls, uid: str, provider_short_name: str):
        record = await cls.get_record(uid, provider_short_name)
        d = {
            "Name": record["intermediary_name"],
            "SearchCode": cls.__get_search_code_from_record(record),
            "ContactName": record["contact"].get("name", None),
            "Phone": record["contact"].get("phone", None),
            "Fax": record["contact"].get("fax", None),
            "Email": record["contact"].get("email", None),
            "Address1": record["addresses"]["business"]["address1"],
            "Address2": record["addresses"]["business"].get("address2", None),
            "City": record["addresses"]["business"]["city"],
            "State": record["addresses"]["business"]["state"],
            "Zip": record["addresses"]["business"]["zip"],
            # TODO!! not sure FinancePro will take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # which may mean they have to be RFC-4122
            "ExternalCompanyGuid": uid,
        }
        return cls(**d)

    @classmethod
    async def get_search_code(cls, uid: str, provider_short_name: str):
        """
        Pulls just the search code for a given intermediary UID.
        Chiefly for setting Agency.OwnerSearchCode.
        Hits the database, so if you are also getting the whole record,
        just use `cls.get_record()`.
        """
        record = await cls.get_record(uid, provider_short_name)
        return cls.__get_search_code_from_record(record)

    @classmethod
    def __get_search_code_from_record(cls, record: dict) -> str:
        credentials = record["intermediary_creds"]
        assert isinstance(
            credentials, dict
        ), "intermediary credentials should be a dictionary"
        assert (
            "SearchCode" in credentials
        ), "intermediary credentials dictionary should have a SearchCode key"
        return credentials["SearchCode"]

    @classmethod
    async def get_record(uid: str, provider_short_name: str):
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                record = cursor.execute(
                    """
                    select pi.*
                    from mapping.provider_intermediary pi
                        join reference.provider p
                            on pi.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pi.intermediary_uid = %(uid)s;
                    """,
                    {"uid": uid, "provider_short_name": provider_short_name},
                ).fetchone()
                if not record:
                    raise NotFoundError(
                        f"no mapping found for intermediary '{uid}' "
                        f"and provider '{provider_short_name}'"
                    )
        return record


class GeneralAgencyDTO(BaseIntermediaryDTO):
    pass


class BrokerDTO(BaseIntermediaryDTO):
    pass


class InsuranceCompanyDTO(BaseCompanyDTO):
    pass


"""
        "TerritoryID": SkipValue,
        "Name": properties["carrier_name"],
        "SearchCode": search_code,
        "ContactName": contact.get("name", SkipValue),
        "Phone": contact.get("phone", SkipValue),
        "Fax": contact.get("fax", SkipValue),
        "Email": contact.get("email", SkipValue),
        "Address1": address.get("address1", SkipValue),
        "Address2": address.get("address2", SkipValue),
        "City": address.get("city", SkipValue),
        "State": address.get("state", SkipValue),
        "Zip": address.get("zip"),
        "ExternalCompanyGuid": SkipValue,
"""


class InsuredDTO(Base):
    SearchCode: Optional[str]
    Name: Optional[str]
    Address1: Optional[str]
    Address2: Optional[str]
    City: Optional[str]
    State: Optional[str]
    Country: Optional[str] = "US"
    Zip: Optional[str]
    Phone: Optional[str]
    Fax: Optional[str]
    Email: Optional[str]
    FEIN: Optional[str]
    DateOfBirth: Optional[str]
    DUNS: Optional[str]
    AgentCustomerID: Optional[str]
    YearsInBusiness: Optional[decimal.Decimal]  # double in the docs
    DBAName: Optional[str]
    ContactName: Optional[str]
    Notes: Optional[str]
    InsuredExternalGuid: Optional[str]  # guid in the docs
    UseRiskAddress: Optional[bool]
    RiskAddress1: Optional[str]
    RiskAddress2: Optional[str]
    RiskCity: Optional[str]
    RiskState: Optional[str]
    RiskCountry: Optional[str]
    RiskZip: Optional[str]

    @property
    def required(self):
        return [
            "SearchCode",  # not listed in the docs as required
            "YearsInBusiness",
            "InsuredExternalGuid",
            "UseRiskAddress",
        ]


"""
            # TODO Russell actually says we "should" use searchCodes to identify insureds.
            # should we consider using something there? maybe wait till we're matching them uniquely?
            "SearchCode": SkipValue,  # application.insured.searchCode,
            "Name": application.insured.name,
            "Address1": application.insured.addresses.business.address1,
            "Address2": application.insured.addresses.business.address2,
            "City": application.insured.addresses.business.city,
            "State": application.insured.addresses.business.state.value,
            "Country": "US",
            "Zip": application.insured.addresses.business.zip,
            "Phone": application.insured.contact.phone,
            "Fax": application.insured.contact.fax,
            "Email": application.insured.contact.email,
            "YearsInBusiness": SkipValue,
            "DBAName": application.insured.dba,
            "InsuredExternalGuid": SkipValue,
            "UseRiskAddress": SkipValue,
"""


class PolicyDTO(Base):
    # TODO QUESTION on InceptionDate, ExpirationDate, DateEntered, and LastModifiedDate:
    # originally a datetime like "0001-01-01T00:00:00". will datetime.date work?
    SiteID: Optional[int]
    ID: Optional[int]
    ReferenceNumber: Optional[str]
    InsuranceCompanyID: Optional[int]
    GeneralAgentID: Optional[int]
    BrokerID: Optional[int]
    InceptionDate: Optional[date]
    ExpirationDate: Optional[date]
    PolicyNumber: Optional[str]
    CoverageType: Optional[str]
    GrossPremium: Optional[decimal.Decimal]
    MinEarnedPercent: Optional[decimal.Decimal]  # NOTE "double" in FinancePro docs
    MinDownPayPercent: Optional[decimal.Decimal]  # NOTE "double" in FinancePro docs
    PolicyFee: Optional[decimal.Decimal]
    PolicyTerm: Optional[decimal.Decimal]
    MinDownPayment: Optional[decimal.Decimal]
    TaxStampFee: Optional[decimal.Decimal]
    BrokerFee: Optional[decimal.Decimal]
    InspectionFee: Optional[decimal.Decimal]
    UnearnedFees: Optional[decimal.Decimal]
    DownPayment: Optional[decimal.Decimal]
    AmountFinanced: Optional[decimal.Decimal]
    DateEntered: Optional[date]
    PolicyType: Optional[Literal["Unspecified", "Normal", "Endorsement", "Additional"]]
    EnteredByUserID: Optional[int]
    EnteredByUserName: Optional[str]
    FLDocStampFee: Optional[decimal.Decimal]
    ShortRate: Optional[bool]
    Auditable: Optional[bool]
    CancelTerms: Optional[int]
    PUCFilings: Optional[bool]
    AccountPolicyID: Optional[int]
    LastModifiedByUserID: Optional[int]
    LastModifiedDate: Optional[date]
    QuoteID: Optional[int]
    ActivatedPolicyID: Optional[int]
    InsuranceCompany: Optional[InsuranceCompanyDTO]
    GeneralAgency: Optional[GeneralAgencyDTO]
    Broker: Optional[BrokerDTO]

    @property
    def required(self):
        return [
            "SiteID",
            "ID",
            "InsuranceCompanyID",
            "GeneralAgentID",
            "BrokerID",
            "InceptionDate",
            "ExpirationDate",
            "GrossPremium",
            "MinEarnedPercent",
            "MinDownPayPercent",
            "PolicyFee",
            "PolicyTerm",
            "MinDownPayment",
            "TaxStampFee",
            "BrokerFee",
            "InspectionFee",
            "UnearnedFees",
            "DownPayment",
            "AmountFinanced",
            "DateEntered",
            "PolicyType",
            "EnteredByUserID",
            "FLDocStampFee",
            "ShortRate",
            "Auditable",
            "CancelTerms",
            "PUCFilings",
            "AccountPolicyID",
            "LastModifiedByUserID",
            "LastModifiedDate",
            "QuoteID",
            "ActivatedPolicyID",
        ]


"""
            "SiteID": SkipValue,
            "ID": SkipValue,
            "InsuranceCompanyID": SkipValue,
            "GeneralAgentID": SkipValue,
            "BrokerID": SkipValue,
            "InceptionDate": f"{policy.inceptionDate}T00:00:00",
            "ExpirationDate": f"{policy.expirationDate}T00:00:00",
            "PolicyNumber": policy.policyNumber,
            "CoverageType": lob,
            "GrossPremium": str(policy.premium),
            # "MinEarnedPercent": policy.minimumEarnedPercent or SkipValue, BENJAMIN skipped this for now as it wasnt on sample request
            "MinEarnedPercent": SkipValue,
            "MinDownPayPercent": SkipValue,
            # "PolicyFee": policy_level_fees[models.PolicyLevelFeeType.POLICY_FEE],
            "PolicyFee": 1,
            "PolicyTerm": policy.policyTerm,
            "MinDownPayment": SkipValue,
            # "TaxStampFee": policy_level_fees[models.PolicyLevelFeeType.TAX_STAMP_FEE],
            # "BrokerFee": policy_level_fees[models.PolicyLevelFeeType.BROKER_FEE],
            # "InspectionFee": policy_level_fees[
            #     models.PolicyLevelFeeType.INSPECTION_FEE
            # ],
            "TaxStampFee": 1,
            "BrokerFee": 1,
            "InspectionFee": 1,
            "UnearnedFees": SkipValue,
            "DownPayment": SkipValue,
            "AmountFinanced": SkipValue,
            "DateEntered": SkipValue,
            "PolicyType": SkipValue,
            "EnteredByUserID": SkipValue,
            "FLDocStampFee": SkipValue,
            # "ShortRate": policy.hasShortRateTerms,
            "ShortRate": SkipValue,  # Benjamin another skip here. Not entirely sure where this comes from along with the others
            "Auditable": SkipValue,
            "CancelTerms": SkipValue,
            # "PUCFilings": policy.hasFilings,
            "PUCFilings": SkipValue,  # Todo make our incoming request Policy fully accomodate all these values and then fill them in again. Not entirely sure why they dont.
            "AccountPolicyID": SkipValue,
            "LastModifiedByUserID": SkipValue,
            "LastModifiedDate": SkipValue,
            "QuoteID": SkipValue,
            "ActivatedPolicyID": SkipValue,
            "InsuranceCompany": {
                k: v for k, v in insurance_company.items() if v is not None
            },
            "GeneralAgency": {k: v for k, v in general_agency.items() if v is not None},
"""


class QuoteDTO(Base):
    # TODO QUESTION on EffectiveDate and FirstPaymentDue:
    # originally a datetime like "0001-01-01T00:00:00". will datetime.date work?
    QuoteNumber: Optional[str]
    Agency: Optional[AgencyDTO]
    Insured: Optional[InsuredDTO]
    ReferenceNumber: Optional[str]
    AccountType: Optional[Literal["Unspecified", "Commercial", "Personal"]]
    PaymentFrequency: Optional[
        Literal[
            "Unspecified",
            "Monthly",
            "Quarterly",
            "SemiAnnual",
            "MonthlyPrePayDown",
            "MonthlyPostPayDown",
            "Annual",
        ]
    ]
    InsuredPaymentMethod: Optional[
        Literal["Unspecified", "Coupons", "ACH", "CreditCard", "Statements"]
    ]
    SetupFee: Optional[decimal.Decimal]
    OverrideCalc: Optional[bool]
    Renewal: Optional[bool]
    NumberOfPayments: Optional[int]
    NumPaymentsTowardsDown: Optional[int]
    AmountFinanced: Optional[decimal.Decimal]
    DownPayment: Optional[decimal.Decimal]
    PaymentAmount: Optional[decimal.Decimal]
    InterestRate: Optional[decimal.Decimal]  # double in the docs
    FirstPaymentDue: Optional[date]
    EffectiveAPR: Optional[decimal.Decimal]  # double in the docs
    DocStampFee: Optional[decimal.Decimal]
    BaseInterestRate: Optional[decimal.Decimal]  # double in the docs
    ExternalQuoteGuid: Optional[str]  # guid in the docs
    Locked: Optional[bool]
    AltFinanceAgreementURL: Optional[str]
    ReturnActivatedAccountURL: Optional[str]
    CalculateQuote: Optional[bool]
    OriginationState: Optional[str]
    StateForLaws: Optional[
        Literal["Unspecified", "Agent", "Insured", "InsuredRisk", "Other"]
    ]  # docs say nillable="true"
    TotalGrossPremium: Optional[decimal.Decimal]
    RateTableName: Optional[str]
    EffectiveDate: Optional[date]
    FinanceCharge: Optional[decimal.Decimal]
    AgentCompensation: Optional[decimal.Decimal]
    Policies: Optional[list[PolicyDTO]]
    SaveQuote: Optional[bool]
    PrevailFee: Optional[decimal.Decimal]
    FundingDelayDays: Optional[int]

    @property
    def required(self):
        return [
            "AccountType",
            "PaymentFrequency",
            "InsuredPaymentMethod",
            "SetupFee",
            "OverrideCalc",
            "Renewal",
            "NumberOfPayments",
            "NumPaymentsTowardsDown",
            "AmountFinanced",
            "DownPayment",
            "PaymentAmount",
            "InterestRate",
            "FirstPaymentDue",
            "EffectiveAPR",
            "DocStampFee",
            "BaseInterestRate",
            "ExternalQuoteGuid",
            "Locked",
            "CalculateQuote",
            "StateForLaws",
            "TotalGrossPremium",
            "EffectiveDate",
            "FinanceCharge",
            "AgentCompensation",
            "SaveQuote",
            "PrevailFee",
            "FundingDelayDays",
        ]


class QuoteResponseDTO(Base):
    QuoteID: Optional[int]
    ImportID: Optional[int]
    Errors: Optional[list]  # docs: ArrayOfError
    RedirectURL: Optional[str]
    ImporterKey: Optional[str]
    Quote: Optional[QuoteDTO]


class Data(Base):
    """
    Each FinancePro provider has to have ways to build their own quote_request and headers from an internal quote.
    """

    quote: quote.Quote
    quote_request: Optional[QuoteDTO]
    quote_response: Optional[QuoteResponseDTO]
    headers: Optional[AuthHeaderDTO]
    agreement_url: Optional[str]

    def for_lake(self):
        result = self.dict()
        result.pop("headers", None)
        return result

    @property
    def quote_request_params(self) -> dict:
        return {
            "q": self.quote.for_xml(),
            "replaceExisting": xsd.SkipValue,
            "_soapheaders": {"AuthHeader": self.headers.for_xml()},
        }

    @property
    def agreement_request_params(self) -> dict:
        assert (
            self.quote_response is not None
        ), "must have a quote before requesting a PFA"
        return {"quoteID": self.quote_response.QuoteID, "_soapheaders": self.headers}


class Connector:
    data: Optional[Data]

    def __init__(self):
        self.url = "https://secure.financepro.net/financepro/webservices/QuoteService.asmx?wsdl"
        self.patch = PatchXml()
        self.client = AsyncClient(wsdl=self.url, plugins=[self.patch])
        self.service_values = {"bind": "QuoteService", "to": "QuoteServiceSoap12"}
        self.service = self.client.bind(
            self.service_values["bind"], self.service_values["to"]
        )
        return

    @classmethod
    def from_data_object(cls, obj: Data):
        return cls(data=deepcopy(obj))

    def get_quote_request_xml(self) -> str:
        """
        View the content of the quote request XML message going out.
        For debugging.
        """
        request_message = self.client.create_message(
            self.service, "SubmitQuote", **self.data.quote_request_params
        )
        request_string = etree.tostring(
            etree.ElementTree(request_message), pretty_print=True, encoding=str
        )
        return request_string

    async def get_quote(self):
        """
        Grab the quote, and update this object with the result!
        """
        await self.to_lake("SubmitQuote", "request")
        response_message = await self.service.SubmitQuote(
            **self.data.quote_request_params
        )
        response_dict = helpers.serialize_object(response_message)
        self.data.quote_response = QuoteResponseDTO(**response_dict)
        await self.to_lake("SubmitQuote", "response")
        return

    def get_agreement_request_xml(self) -> str:
        """
        View the content of the premium finance agreement XML message going out.
        For debugging.
        """
        request_message = self.client.create_message(
            self.service, "GetQuoteAgreementURL", **self.data.agreement_request_params
        )
        request_string = etree.tostring(
            etree.ElementTree(request_message), pretty_print=True, encoding=str
        )
        return request_string

    async def get_agreement(self):
        """
        Grab the PFA URL, and update this object with the result!
        """
        await self.to_lake("GetQuoteAgreementURL", "request")
        response_message = await self.service.GetQuoteAgreementURL(
            **self.data.agreement_request_params
        )
        self.data.agreement_url = helpers.serialize_object(response_message)
        await self.to_lake("GetQuoteAgreementURL", "response")
        return

    async def to_lake(
        self,
        method: Literal["SubmitQuote", "GetQuoteAgreementURL"],
        type: Literal["request", "response"],
    ):
        # TODO PSEUDOCODE this will not work we need to code it
        # but it will pass for now without sending anything to the data lake
        # SOMETHING LIKE THIS
        d = {
            "url": self.url,
            "service": {self.service_values["bind"]: self.service_values["to"]},
            "method": method,
            "type": type,
            "timestamp": datetime.now().isoformat(),
            "data": self.data.for_lake(),
        }
        # AND THEN DON'T JUST RETURN d; SEND IT TO THE DATA LAKE (!)
        # TODO **decide the best filenames and paths to use**
        # this is critical so that everything is easy to find
        # TODO maybe there's a better word than "type"?
        # that word is so overused.
        return d


"""
                "Agency": {k: v for k, v in agency.items() if v is not None},
                "Insured": {k: v for k, v in insured.items() if v is not None},
                "AccountType": application.type,
                "PaymentFrequency": "Monthly",
                "InsuredPaymentMethod": SkipValue,
                # "SetupFee": application_level_fees[
                #     models.ApplicationLevelFeeType.SETUP_FEE
                # ],
                "SetupFee": 1.0,
                "OverrideCalc": SkipValue,
                "Renewal": SkipValue,
                "NumberOfPayments": SkipValue,
                "NumPaymentsTowardsDown": SkipValue,
                "AmountFinanced": SkipValue,
                "DownPayment": SkipValue,
                "PaymentAmount": SkipValue,
                "InterestRate": SkipValue,
                "FirstPaymentDue": SkipValue,
                "EffectiveAPR": SkipValue,
                # "DocStampFee": application_level_fees[
                #     models.ApplicationLevelFeeType.DOC_STAMP_FEE
                # ],
                "DocStampFee": 1.0,
                "BaseInterestRate": SkipValue,
                "ExternalQuoteGuid": SkipValue,
                "Locked": SkipValue,
                "CalculateQuote": True,
                "StateForLaws": SkipValue,
                "TotalGrossPremium": SkipValue,
                "EffectiveDate": SkipValue,
                "FinanceCharge": SkipValue,
                "AgentCompensation": SkipValue,
                "Policies": {
                    "Policy": [
                        get_policy_for_quote_request(
                            p, provider=pf_provider, application=application
                        )
                        for p in application.policies
                    ]
                },
                "SaveQuote": True,
                "PrevailFee": SkipValue,
                "FundingDelayDays": SkipValue,
            },
            "replaceExisting": SkipValue,
            "_soapheaders": soap_headers,
"""


class PatchXml(Plugin):
    """
    A Zeep plugin that patches XML messages to remove elements that contain the literal string "SkipValue".
    """

    """Workaround: Skip elements that *say* they're skipped, but really just say "SkipValue" as a literal string."""

    # https://github.com/mvantellingen/python-zeep/issues/826#issuecomment-421286979
    def egress(self, envelope, http_headers, operation, binding_options):
        """
        Modifies the outgoing SOAP message to remove elements that contain the literal string "SkipValue".
        """
        request_message = etree.tostring(envelope).decode("utf-8")

        # SKIP THIS PATTERN:
        # any number of whitespace characters, optionally
        # and then SkipValue, surrounded by matching XML tags
        # the XML tags can have an auto-generated "nsx" namespace, where x is a single digit
        # and they can even define that namespace (which sometimes happens automatically) with xmlns=...
        not_skipped = re.compile(
            r'(?:\s+)?<(?:(?P<namespace>ns\d):)?(?P<tagname>\b\w+\b)(?: xmlns:(?P=namespace)="(?P<href>[^"]+)")?>SkipValue</(?:(?P=namespace):)?(?P=tagname)>'
        )

        # check whether envelope contains incorrect XML:
        if re.search(not_skipped, request_message):
            request_message = re.subn(not_skipped, "", request_message)[0]
            parser = etree.XMLParser()
            new_envelope = etree.XML(request_message, parser=parser)
            return new_envelope, http_headers
        # if no patching required, return unmodified envelope:
        else:
            return envelope, http_headers
