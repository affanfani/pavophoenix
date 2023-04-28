# TODO this file should actually be moved inside a `providers` directory
# for some reason I couldn't get the imports to work
from typing import Optional, Any, Literal, Generator
import decimal, re, json
from datetime import datetime, date
from pydantic import PrivateAttr
from lxml import etree
from zeep import xsd, helpers, Plugin, AsyncClient
from psycopg.rows import dict_row
from app.utils import io, db
from .. import (
    base,
    application as appl,
    quote,
    agency as agcy,
    insured as insd,
    fee,
)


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
        return dict(self.__xmlish_items())

    def __xmlish_items(self) -> Generator:
        """
        Generate key-value pairs for `for_xml()`.
        """
        for k, v in dict(self).items():
            if v is None:
                if k in self.required:
                    # if it's missing but required for zeep XML validation,
                    # set it to zeep's xsd.SkipValue constant,
                    # which was intended for exactly this scenario
                    yield k, xsd.SkipValue
                else:
                    # otherwise just skip it
                    # no need to gum up our XML requests
                    continue
            elif isinstance(v, Base):
                yield k, v.for_xml()
            elif isinstance(v, list):
                yield k, list(Base.__list_for_xml(v))
            elif isinstance(v, date):
                # TODO QUESTION do we need this?
                # or does zeep handle this conversion for us?
                # in any case this is the date format for FinancePro
                yield k, f"{v}T00:00:00"
            else:
                # TODO QUESTION any other type conversions like that?
                yield k, v

    @classmethod
    def __list_for_xml(cls, obj: list) -> Generator:
        """
        Helper for `__xmlish_items()` for `for_xml()`,
        for when the value in question is a list,
        which may have Base elements in it or may not.
        """
        for item in obj:
            if isinstance(item, Base):
                yield item.for_xml()
            else:
                yield item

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
        classes = cls.get_classes()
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
            d["OwnerSearchCode"] = classes["Intermediary"].get_search_code(
                obj.ga_intermediary_uid, provider_short_name
            )
        return cls(**d)

    @classmethod
    async def get_search_code(cls, agency_uid: str, provider_short_name: str):
        async with db.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pa.*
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
                )
                record = await cursor.fetchone()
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

    @classmethod
    def get_classes(cls):
        """
        Override this to use your own classes.
        """
        return {"Intermediary": IntermediaryDTO}

    @property
    def required(self):
        result = super().required
        result.append("AddIfNotFound")
        return result


class IntermediaryDTO(BaseCompanyDTO):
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
        async with db.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pi.*
                    from mapping.provider_intermediary pi
                        join reference.provider p
                            on pi.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pi.intermediary_uid = %(uid)s;
                    """,
                    {"uid": uid, "provider_short_name": provider_short_name},
                )
                record = await cursor.fetchone()
                if not record:
                    raise NotFoundError(
                        f"no mapping found for intermediary '{uid}' "
                        f"and provider '{provider_short_name}'"
                    )
        return record


class InsuranceCompanyDTO(BaseCompanyDTO):
    @classmethod
    async def from_uid(cls, uid: str, provider_short_name: str):
        record = await cls.get_record(uid, provider_short_name)
        d = {
            "Name": record["carrier_name"],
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
    def __get_search_code_from_record(cls, record: dict) -> str:
        credentials = record["carrier_creds"]
        assert isinstance(
            credentials, dict
        ), "carrier credentials should be a dictionary"
        assert (
            "SearchCode" in credentials
        ), "carrier credentials dictionary should have a SearchCode key"
        return credentials["SearchCode"]

    @classmethod
    async def get_record(uid: str, provider_short_name: str):
        async with db.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pc.*
                    from mapping.provider_carrier pc
                        join reference.provider p
                            on pi.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pi.carrier_uid = %(uid)s;
                    """,
                    {"uid": uid, "provider_short_name": provider_short_name},
                )
                record = await cursor.fetchone()
                if not record:
                    raise NotFoundError(
                        f"no mapping found for carrier '{uid}' "
                        f"and provider '{provider_short_name}'"
                    )
        return record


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

    @classmethod
    def from_insured(cls, obj: insd.Insured):
        # NOTE doesn't need to be async; doesn't interact with the DB or anything else
        d = {
            # NOTE skipping FEIN, DateOfBirth, DUNS, AgentCustomerID (though this could be our uid?), YearsInBusiness, Notes
            # TODO skipping SearchCode for the moment. Asked Capital: Can we use our UID for that?
            "Name": obj.name,
            "Address1": obj.addresses.business.address1,
            "Address2": obj.addresses.business.address2,
            "City": obj.addresses.business.city,
            "State": obj.addresses.business.state,
            "Zip": obj.addresses.business.zip,
            "Phone": obj.contact.phone,
            "Fax": obj.contact.fax,
            "Email": obj.contact.email,
            "DBAName": obj.dba,
            "ContactName": obj.contact.name,
            # TODO!! not sure FinancePro will take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # which may mean they have to be RFC-4122
            "ExternalCompanyGuid": obj.uid,
        }
        return cls(**d)

    @property
    def required(self):
        return [
            "SearchCode",  # not listed in the docs as required
            "YearsInBusiness",
            "InsuredExternalGuid",
            "UseRiskAddress",
        ]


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
    GeneralAgency: Optional[IntermediaryDTO]
    Broker: Optional[IntermediaryDTO]
    _defaulted: Optional[dict[str, Any]] = PrivateAttr()

    @classmethod
    def yield_from_quote(cls, obj: quote.Quote) -> Generator:
        for policy_quote in obj.policies:
            yield cls.from_quote(policy_quote.policy_uid)

    @classmethod
    def from_quote(cls, obj: quote.Quote, policy_uid: str):
        classes = cls.get_classes()
        # TODO!! requires an Application.get_policy() method
        p = obj.application.get_policy(policy_uid)
        if p.policy_term_unit != "months":
            raise NotImplementedError(
                "currently all policy terms are measured in months"
            )
        # NOTE: these do not ever make sense to be defaulted
        d = {
            "ReferenceNumber": policy_uid,
            "InsuranceCompany": classes["InsuranceCompany"].from_uid(p.carrier.uid),
            "CoverageType": cls.get_lob_alias(p.lob_uid),
            "GrossPremium": p.premium,
        }
        # NOTE all of these should be populated
        # not just officially (via SkipValue) but really
        # because they're important
        # NOTE some of these probably should be defaultable either
        # but I'm leaving the door open
        defaultable = {
            "InceptionDate": "inception_date",
            "ExpirationDate": "expiration_date",
            "PolicyNumber": "policy_number",
            "MinEarnedPercent": "minimum_earned_percent",
            "PolicyTerm": "policy_term",
            "ShortRate": "has_short_rate_terms",
            "CancelTerms": "days_to_cancel",
            "PUCFilings": "has_filings",
        }
        defaulted = cls.get_defaults(obj, policy_uid)
        missing = []
        for k, v in defaultable.items():
            this_value = getattr(p, v)
            if this_value is not None:
                d[k] = this_value
                defaulted.pop(k, None)
            elif v not in defaulted:
                missing.append(v)
            else:
                d[k] = defaulted[v]
        if len(missing):
            # TODO LOW PRIORITY this is crappy error handling
            # but it shouldn't really happen
            raise Exception(
                f"policy '{policy_uid}' is missing these fields, "
                f"with no default: {json.dumps(missing, indent=4)}"
            )
        # NOTE currently only the first 2 of these are implemented
        # but they're all possible now! 🎉
        fee_types = {
            "PolicyFee": fee.PolicyLevelFeeType.POLICY_FEE,
            "TaxStampFee": fee.PolicyLevelFeeType.TAX_STAMP_FEE,
            "BrokerFee": fee.PolicyLevelFeeType.BROKER_FEE,
            "InspectionFee": fee.PolicyLevelFeeType.INSPECTION_FEE,
        }
        for k, v in fee_types:
            amount = p.get_fee(v)
            if amount is not None:
                d[k] = amount
        # NOTE add entities
        d.update(cls.get_entities(obj, policy_uid))
        this = cls(**d)
        # NOTE remember which fields have been defaulted
        this._defaulted = defaulted
        return this

    @classmethod
    def get_entities(
        cls, obj: quote.Quote, policy_uid: str
    ) -> dict[str, IntermediaryDTO]:
        """
        Hammer the quote's intermediaries into a format FinancePro understands.

        In FinancePro, if the agency has a true "GeneralAgency", they are always first,
        and there's still room for a second under the "Broker" field.
        If the agency is not coming through a GeneralAgency, there is room for 2:
        the first as GA, the second as broker.
        """
        classes = cls.get_classes()
        entities, entity_names = [], ["GeneralAgency", "Broker"]
        # TODO!! requires Application.ga_intermediary_uid
        if obj.application.ga_intermediary_uid:
            entities.append(
                classes["Intermediary"].from_uid(obj.application.ga_intermediary_uid)
            )
        # TODO!! requires an Application.get_policy() method
        p = obj.application.get_policy(policy_uid)
        if p.intermediaries_same_as_application:
            if obj.application.intermediaries:
                # TODO!! needs an application.get_intermediary(placement: int)
                for i in range(1, len(obj.application.intermediaries) + 1):
                    entities.append(
                        classes["Intermediary"].from_uid(
                            obj.application.get_intermediary(i)
                        )
                    )
        else:
            if p.intermediaries:
                # TODO!! needs a policy.get_intermediary(placement: int)
                for i in range(1, len(p.intermediaries) + 1):
                    entities.append(
                        classes["Intermediary"].from_uid(p.get_intermediary(i))
                    )
        return dict(zip(entity_names[: len(entities)], entities))

    @classmethod
    async def get_lob_alias(cls, lob_uid: str, provider_short_name: str) -> str:
        async with db.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pl.*
                    from mapping.provider_lob pl
                        join reference.provider p
                            on pa.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pa.lob_uid = %(lob_uid)s;
                    """,
                    {
                        "lob_uid": lob_uid,
                        "provider_short_name": provider_short_name,
                    },
                )
                record = await cursor.fetchone()
                if not record:
                    raise NotFoundError(
                        f"no mapping found for line of business '{lob_uid}' "
                        f"and provider '{provider_short_name}'"
                    )
                return record["lob_alias"]

    @classmethod
    def get_defaults(cls, obj: quote.Quote, policy_uid: str) -> Optional[dict]:
        # TODO!! requires Application.get_policy()
        lobs_with_filings = []
        return {
            "minimum_earned_percent": 0,
            "has_short_rate_terms": False,
            "days_to_cancel": 10,
            "has_filings": obj.application.get_policy(policy_uid).lob
            in lobs_with_filings,
        }

    @classmethod
    def get_classes(cls):
        """
        Override this to use your own classes.
        """
        return {
            "InsuranceCompany": InsuranceCompanyDTO,
            "Intermediary": IntermediaryDTO,
        }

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

    @property
    def defaulted(self):
        if not hasattr(self, "_defaulted"):
            return []
        return self._defaulted


class QuoteDTO(Base):
    # TODO QUESTION on EffectiveDate and FirstPaymentDue:
    # originally a datetime like "0001-01-01T00:00:00". will datetime.date work?
    QuoteNumber: Optional[str]
    Agency: Optional[AgencyDTO]
    Insured: Optional[InsuredDTO]
    ReferenceNumber: Optional[str]
    # TODO SOMEDAY PaymentFrequency and even AccountType may vary in the far future
    AccountType: Optional[
        Literal["Unspecified", "Commercial", "Personal"]
    ] = "Commercial"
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
    ] = "Monthly"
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
    CalculateQuote: Optional[bool] = True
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
    SaveQuote: Optional[bool] = True
    PrevailFee: Optional[decimal.Decimal]
    FundingDelayDays: Optional[int]

    @classmethod
    def from_quote(cls, obj: quote.Quote):
        classes = cls.get_classes()
        d = {
            # NOTE skipping ExternalQuoteGuid; using ReferenceNumber instead
            "Agency": classes["Agency"].from_agency(
                agcy.Agency.from_uid(obj.application.agency_uid)
            ),
            "Insured": classes["Insured"].from_insured(
                insd.Insured.from_uid(obj.application.insured_uid)
            ),
            "ReferenceNumber": obj.uid,
            "Policies": list(classes["Policy"].yield_from_quote(obj)),
        }
        # NOTE currently none of these are implemented
        # but they're all possible now! 🎉
        fee_types = {
            "TaxStampFee": fee.ApplicationLevelFeeType.SETUP_FEE,
            "PolicyFee": fee.ApplicationLevelFeeType.DOC_STAMP_FEE,
        }
        for k, v in fee_types:
            amount = obj.application.get_fee(v)
            if amount is not None:
                d[k] = amount
        return cls(**d)

    def get_policy(self, policy_uid: str) -> Optional[PolicyDTO]:
        if not self.Policies:
            return None
        these = {this.ReferenceNumber: this for this in self.Policies}
        return these.get(policy_uid, None)

    @classmethod
    def get_classes(cls):
        """
        Override this to use your own classes.
        """
        return {"Agency": AgencyDTO, "Insured": InsuredDTO, "Policy": PolicyDTO}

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

    @classmethod
    async def from_quote(cls, obj: quote.Quote):
        classes = cls.get_classes()
        d = {"quote": obj, "quote_request": classes["Quote"].from_quote(obj)}
        return cls(**d)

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

    @classmethod
    def get_classes(cls):
        """
        Override this to use your own classes.
        """
        return {"Quote": QuoteDTO}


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
        return cls(data=obj)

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

    def update_quote(self, q: quote.Quote):
        # start verified; update if something needs verification; set at end
        verified = True
        q.please_verify = None

        # TODO!! SOON what happens if a quote is declined?
        # TODO!! SOON how will I handle errors if any arise?
        # (hopefully we'll have sorted out things that cause errors *proactively*)
        incoming = self.data.quote_response.Quote
        qt = {
            "due_at_signing": incoming.DownPayment,
            "amount_financed": incoming.AmountFinanced,
            "number_of_payments": incoming.NumberOfPayments,
            "payment_amount": incoming.PaymentAmount,
            "first_payment_due": incoming.FirstPaymentDue,
            "base_interest_rate": incoming.BaseInterestRate,
            "interest_rate": incoming.InterestRate,
            "finance_charge": incoming.FinanceCharge,
            "effective_apr": incoming.EffectiveAPR,
        }
        if q.parent.fees:
            qt["fees"] = [
                fee.ApplicationLevelFeeQuote.from_fee(fee_amount)
                for fee_amount in q.parent.fees
            ]
        q.quote_terms = quote.QuoteTerms(**qt)
        if self.data.agreement_url:
            if q.agreements:
                q.agreements.unsigned = self.data.agreement_url
                if q.agreements.signed:
                    q.agreements.signed = None
        q.external_id = self.data.quote_response.Quote.QuoteNumber
        for response_policy in self.data.quote_response.Quote.Policies:
            uid = response_policy.ReferenceNumber
            request_policy = self.data.quote_request.get_policy(uid)
            policy_quote = q.get_policy_quote(uid)
            if not request_policy or not policy_quote:
                # TODO! NOW QUESTION not really sure if this is how it works
                # I've asked Capital whether we get to set the ReferenceNumber
                # and use it to match incoming policies with outgoing ones
                raise Exception(
                    f"FinancePro policy ReferenceNumber not recognized: {uid}"
                )
            policy_quote.due_at_signing = response_policy.DownPayment
            policy_quote.amount_financed = response_policy.AmountFinanced
            policy_quote.defaulted = request_policy.defaulted
            if len(request_policy.defaulted):
                verified = False
                if not q.please_verify:
                    q.please_verify = {}
                endpoint = f"/policy/{uid}"
                q.please_verify[endpoint] = request_policy.defaulted
        q.refreshed = True
        q.verified = verified
        q.accepted = False
        q._synced_with_db = False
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
