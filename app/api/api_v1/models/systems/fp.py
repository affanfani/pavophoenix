# TODO this file should actually be moved inside a `providers` directory
# for some reason I couldn't get the imports to work
import time, os
from typing import Optional, Any, Literal, Generator
import decimal, re, json
from datetime import datetime, date
from pathlib import Path
from pydantic import PrivateAttr
from lxml import etree
from zeep import xsd, helpers, Plugin, AsyncClient
from psycopg.rows import dict_row
from app.utils import db, params
from aws_lambda_powertools import Metrics, Logger, Tracer

from .. import (
    base,
    quote as qt,
    agency as agcy,
    insured as insd,
    fee,
)

# Set up logger
logger = Logger(level="INFO")
tracer = Tracer()
metrics = Metrics()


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
                yield k, str(v)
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

    @classmethod
    def get_classes(cls):
        return {}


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
    """
    If subclassing AuthHeaderDTO, also subclass Data with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["AuthHeader"] = AuthHeaderDTO  # 🚨 where AuthHeaderDTO points to *your* class of course
            return classes
    """

    Key: Optional[str]
    Login: Optional[LoginDTO]
    SiteID: Optional[int]
    LogImport: Optional[bool] = True

    @classmethod
    async def from_quote(cls, obj: qt.Quote):
        credentials = await cls.get_credentials_from_quote(obj)
        return cls(**credentials)

    @classmethod
    async def from_short_names(
        cls, provider_short_name: str, ga_short_name: str = None
    ):
        credentials = await cls.get_credentials(provider_short_name, ga_short_name)
        return cls(**credentials)

    @classmethod
    async def get_credentials_from_quote(cls, obj: qt.Quote):
        """
        Subclass this to change how headers are determined for this provider from a given quote.
        In some cases, for some providers, it depends only on the provider;
        for other cases it depends on the GA as well.
        We pass in the whole quote to make this logic flexible and future-proof.
        """
        return await cls.get_credentials(
            obj.parameters.provider_short_name, obj.parent.ga_short_name
        )

    @classmethod
    async def get_credentials(cls, provider_short_name: str, ga_short_name: str = None):
        key_prefix = f"providers/{provider_short_name}/{ga_short_name}"
        login = await params.get_parameters(
            [
                "FirstName",
                "LastName",
                "Email",
                "Phone",
                "LoginName",
                "LoginPassword",
                "UserID",
            ],
            prefix=key_prefix,
        )
        credentials = await params.get_parameters(
            ["Key", "SiteID", "LogImport"], prefix=key_prefix
        )
        credentials["Login"] = login
        return credentials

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


class IntermediaryDTO(BaseCompanyDTO):
    """
    If subclassing IntermediaryDTO, also subclass AgencyDTO with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Intermediary"] = IntermediaryDTO  # 🚨 where IntermediaryDTO points to *your* class of course
            return classes
    """

    @classmethod
    async def from_uid(cls, uid: str, provider_short_name: str):
        record = await cls.get_record(uid, provider_short_name)
        d = {
            "Name": record["intermediary_name"],
            "SearchCode": cls.__get_search_code_from_record(record),
            "ContactName": (record["contact"] or {}).get("name", None),
            "Phone": (record["contact"] or {}).get("phone", None),
            "Fax": (record["contact"] or {}).get("fax", None),
            "Email": (record["contact"] or {}).get("email", None),
            "Address1": (record["addresses"] or {})
            .get("business", {})
            .get("address1", None),
            "Address2": (record["addresses"] or {})
            .get("business", {})
            .get("address2", None),
            "City": (record["addresses"] or {}).get("business", {}).get("city", None),
            "State": (record["addresses"] or {}).get("business", {}).get("state", None),
            "Zip": (record["addresses"] or {}).get("business", {}).get("zip", None),
            # FinancePro will not take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # and they have to be RFC-4122 (especially all hex characters)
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
    async def get_record(cls, uid: str, provider_short_name: str):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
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
    """
    If subclassing InsuranceCompanyDTO, also subclass PolicyDTO with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["InsuranceCompany"] = InsuranceCompanyDTO  # 🚨 where InsuranceCompanyDTO points to *your* class of course
            return classes
    """

    @classmethod
    async def from_uid(cls, uid: str, provider_short_name: str):
        record = await cls.get_record(uid, provider_short_name)
        d = {
            "Name": record["carrier_name"],
            "SearchCode": cls.__get_search_code_from_record(record),
            "ContactName": (record["contact"] or {}).get("name", None),
            "Phone": (record["contact"] or {}).get("phone", None),
            "Fax": (record["contact"] or {}).get("fax", None),
            "Email": (record["contact"] or {}).get("email", None),
            "Address1": (record["addresses"] or {})
            .get("business", {})
            .get("address1", None),
            "Address2": (record["addresses"] or {})
            .get("business", {})
            .get("address2", None),
            "City": (record["addresses"] or {}).get("business", {}).get("city", None),
            "State": (record["addresses"] or {}).get("business", {}).get("state", None),
            "Zip": (record["addresses"] or {}).get("business", {}).get("zip", None),
            # FinancePro will not take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # and they have to be RFC-4122 (especially all hex characters)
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
    async def get_record(cls, uid: str, provider_short_name: str):
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pc.*
                    from mapping.provider_carrier pc
                        join reference.provider p
                            on pc.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pc.carrier_uid = %(uid)s;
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


class AgencyDTO(BaseCompanyDTO):
    """
    If subclassing AgencyDTO, also subclass QuoteDTO with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Agency"] = AgencyDTO  # 🚨 where AgencyDTO points to *your* class of course
            return classes
    """

    AddIfNotFound: Optional[bool] = True
    OwnerSearchCode: Optional[str]

    @classmethod
    async def from_agency(
        cls, obj: agcy.Agency, provider_short_name: str, add_if_not_found: bool = True
    ):
        logger.info(obj)
        d = {
            "Name": obj.name,
            "SearchCode": await cls.get_search_code(
                obj.uid, provider_short_name, add_if_not_found
            ),
            "ContactName": obj.contact.name,
            "Phone": obj.contact.phone,
            "Fax": obj.contact.fax,
            "Email": obj.contact.email,
            "Address1": obj.addresses.business.address1,
            "Address2": obj.addresses.business.address2,
            "City": obj.addresses.business.city,
            "State": obj.addresses.business.state,
            "Zip": obj.addresses.business.zip,
            # FinancePro will not take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # and they have to be RFC-4122 (especially all hex characters)
        }
        if obj.ga_uid:
            d["OwnerSearchCode"] = await cls.get_classes()[
                "Intermediary"
            ].get_search_code(obj.ga_intermediary_uid, provider_short_name)
        return cls(**d)

    @classmethod
    async def get_search_code(
        cls, agency_uid: str, provider_short_name: str, add_if_not_found: bool
    ):
        """
        Returns a SearchCode if we have one for the given agency and provider.
        If none is found, and `add_if_not_found` is True, returns None.
        If none if found and `add_if_not_found` is False, raises a NotFoundError.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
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
                    if add_if_not_found:
                        return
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

    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Intermediary"] = IntermediaryDTO
        return classes


class InsuredDTO(Base):
    """
    If subclassing InsuredDTO, also subclass QuoteDTO with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Insured"] = InsuredDTO  # 🚨 where InsuredDTO points to *your* class of course
            return classes
    """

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
    async def from_insured(cls, obj: insd.Insured):
        """
        Not actually asynchronous, but making it async for consistency and ease.
        """
        d = {
            # NOTE skipping FEIN, DateOfBirth, DUNS, AgentCustomerID (though this could be our uid?), YearsInBusiness, Notes
            # NOTE Todd at Capital says it's *preferred* we use our own UIDs as insured search codes
            "SearchCode": obj.uid,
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
            # FinancePro will not take our UIDs as GUIDs
            # they're listed in the XML schema as actual "GUIDs"
            # and they have to be RFC-4122 (especially all hex characters)
        }
        if (
            cls.always_use_risk_address()
            or not obj.addresses.risk_matches_business_address
        ):
            # NOTE already validated in address.py that if risk address doesn't match business address, risk address is present
            risk_address = obj.addresses.risk or obj.addresses.business
            d["UseRiskAddress"] = True
            d["RiskAddress1"] = risk_address.address1
            d["RiskAddress2"] = risk_address.address2
            d["RiskCity"] = risk_address.city
            d["RiskState"] = risk_address.state
            d["RiskCountry"] = "US"
            d["RiskZip"] = risk_address.zip
        return cls(**d)

    @classmethod
    def always_use_risk_address(cls):
        """
        Override this for providers who ask us always to include the risk address.
        """
        return False

    @property
    def required(self):
        return [
            "SearchCode",  # not listed in the docs as required
            "YearsInBusiness",
            "InsuredExternalGuid",
            "UseRiskAddress",
        ]


class PolicyDTO(Base):
    """
    If subclassing PolicyDTO, also subclass QuoteDTO with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Policy"] = PolicyDTO  # 🚨 where PolicyDTO points to *your* class of course
            return classes
    """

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
    async def yield_from_quote(cls, obj: qt.Quote) -> Generator:
        for policy_quote in obj.policies:
            logger.info(policy_quote)
            yield await cls.from_quote(obj, policy_uid=policy_quote.policy_uid)

    @classmethod
    async def from_quote(cls, obj: qt.Quote, policy_uid: str):
        logger.info(policy_uid)
        p = obj.parent.get_policy(policy_uid)
        logger.info(p)
        if p.policy_term_unit != "months":
            raise NotImplementedError(
                "currently all policy terms are measured in months"
            )
        # NOTE: these do not ever make sense to be defaulted
        carrier = obj.parent.carrier if p.carrier_same_as_application else p.carrier
        d = {
            "ReferenceNumber": policy_uid,
            "InsuranceCompany": await cls.get_classes()["InsuranceCompany"].from_uid(
                carrier.uid,
                obj.parameters.provider_short_name,
            ),
            "CoverageType": await cls.get_lob_alias(
                p.lob_uid, obj.parameters.provider_short_name
            ),
            "GrossPremium": p.premium,
        }
        # NOTE all of these should be populated
        # not just officially (via SkipValue)
        # but because they're important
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
        for fp_name, pavo_name in defaultable.items():
            this_value = getattr(p, pavo_name)
            if this_value is not None:
                d[fp_name] = this_value
                defaulted.pop(pavo_name, None)
            elif pavo_name not in defaulted:
                missing.append(pavo_name)
            else:
                d[fp_name] = defaulted[pavo_name]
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
        for k, v in fee_types.items():
            amount = p.get_fee(v)
            if amount is not None:
                d[k] = amount
        # NOTE add entities
        entities = await cls.get_entities(obj, policy_uid)
        d.update(**entities)
        result = cls(**d)
        # NOTE remember which fields have been defaulted
        result._defaulted = defaulted
        return result

    @classmethod
    async def get_entities(
        cls, obj: qt.Quote, policy_uid: str
    ) -> dict[str, IntermediaryDTO]:
        """
        Hammer the quote's intermediaries into a format FinancePro understands.

        In FinancePro, if the agency has a true "GeneralAgency", they are always first,
        and there's still room for a second under the "Broker" field.
        If the agency is not coming through a GeneralAgency, there is room for 2:
        the first as GA, the second as broker.
        """
        entities, entity_names = [], ["GeneralAgency", "Broker"]
        if obj.parent.ga_intermediary_uid:
            entities.append(
                await cls.get_classes()["Intermediary"].from_uid(
                    obj.parent.ga_intermediary_uid, obj.parameters.provider_short_name
                )
            )
        p = obj.parent.get_policy(policy_uid)

        # NOTE from Benjamin 2023-08-23
        # not entirely sure why I used from_uid here, but I'm going with it for the moment
        # from_uid takes a UID
        # I'd previously just used ....get_intermediary(i) as the first argument;
        # to make it work I've added .uid
        if p.intermediaries_same_as_application:
            if obj.parent.intermediaries:
                for i in range(1, len(obj.parent.intermediaries) + 1):
                    entities.append(
                        await cls.get_classes()["Intermediary"].from_uid(
                            obj.parent.get_intermediary(i).uid,
                            obj.parameters.provider_short_name,
                        )
                    )
        else:
            if p.intermediaries:
                for i in range(1, len(p.intermediaries) + 1):
                    entities.append(
                        await cls.get_classes()["Intermediary"].from_uid(
                            p.get_intermediary(i).uid,
                            obj.parameters.provider_short_name,
                        )
                    )
        return dict(zip(entity_names[: len(entities)], entities))

    @classmethod
    async def get_lob_alias(cls, lob_uid: str, provider_short_name: str) -> str:
        logger.info(lob_uid)
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pl.*
                    from mapping.provider_lob pl
                        join reference.provider p
                            on pl.provider_uid = p.provider_uid
                    where p.short_name = %(provider_short_name)s
                        and pl.lob_uid = %(lob_uid)s;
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
    def get_defaults(cls, obj: qt.Quote, policy_uid: str) -> Optional[dict]:
        lobs_with_filings = []
        return {
            "minimum_earned_percent": 0,
            "has_short_rate_terms": False,
            "days_to_cancel": 10,
            "has_filings": obj.parent.get_policy(policy_uid).lob in lobs_with_filings,
        }

    @property
    def defaulted(self):
        if not hasattr(self, "_defaulted"):
            return {}
        return self._defaulted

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

    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["InsuranceCompany"] = InsuranceCompanyDTO
        classes["Intermediary"] = IntermediaryDTO
        return classes


class ArrayOfPolicyDTO(Base):
    Policy: list[PolicyDTO]


class QuoteDTO(Base):
    """
    If subclassing QuoteDTO, also subclass Data with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Quote"] = QuoteDTO  # 🚨 where QuoteDTO points to *your* class of course
            return classes
    """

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
    ]
    TotalGrossPremium: Optional[decimal.Decimal]
    RateTableName: Optional[str]
    EffectiveDate: Optional[date]
    FinanceCharge: Optional[decimal.Decimal]
    AgentCompensation: Optional[decimal.Decimal]
    Policies: Optional[ArrayOfPolicyDTO]
    SaveQuote: Optional[bool] = True
    PrevailFee: Optional[decimal.Decimal]
    FundingDelayDays: Optional[int]

    @classmethod
    async def from_quote(cls, obj: qt.Quote):
        agency_class = cls.get_classes()["Agency"]
        insured_class = cls.get_classes()["Insured"]
        policy_class = cls.get_classes()["Policy"]
        agency = await agcy.Agency.from_uid(obj.agency_uid)
        policies = []
        async for policy in policy_class.yield_from_quote(obj):
            policies.append(policy)
        d = {
            "Agency": await agency_class.from_agency(
                agency, provider_short_name=obj.parameters.provider_short_name
            ),
            "Insured": await insured_class.from_insured(obj.parent.insured),
            "ReferenceNumber": obj.uid,
            "Policies": ArrayOfPolicyDTO(Policy=policies),
        }
        if (
            obj.external_identifiers
            and isinstance(obj.external_identifiers, dict)
            and "QuoteNumber" in obj.external_identifiers
        ):
            d["QuoteNumber"] = obj.external_identifiers["QuoteNumber"]
        # NOTE currently none of these are implemented
        # but they're all possible now! 🎉
        fee_types = {
            "TaxStampFee": fee.ApplicationLevelFeeType.SETUP_FEE,
            "PolicyFee": fee.ApplicationLevelFeeType.DOC_STAMP_FEE,
        }
        for k, v in fee_types.items():
            amount = obj.parent.get_fee(v)
            if amount is not None:
                d[k] = amount
        return cls(**d)

    def get_policy(self, policy_uid: str) -> Optional[PolicyDTO]:
        if not self.Policies or not self.Policies.Policy:
            return None
        these = {this.ReferenceNumber: this for this in self.Policies.Policy}
        return these.get(policy_uid, None)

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

    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Agency"] = AgencyDTO
        classes["Insured"] = InsuredDTO
        classes["Policy"] = PolicyDTO
        return classes


class ErrorDTO(Base):
    PolicyID: Optional[int]
    ErrorCode: Optional[
        Literal[
            "Unspecified",
            "GenericError",
            "PolicyRequired",
            "LoginPasswordRequired",
            "LoginNameRequired",
            "AgencyNameRequired",
            "AgencyAddress1Required",
            "AgencyCityRequired",
            "AgencyStateRequired",
            "AgencyPostalCodeRequired",
            "AgencyPhoneRequired",
            "AgencyMatchNotFound",
            "InsuredPhoneRequired",
            "InsuredAddress1Required",
            "InsuredCityRequired",
            "InsuredStateRequired",
            "InsuredPostalCodeRequired",
            "InsuredNameRequired",
            "InceptionDateRequired",
            "ExpirationDateRequired",
            "GrossPremiumRequired",
            "CoverageTypeRequired",
            "InsuranceCompanyMatchNotFound",
            "GeneralAgencyMatchNotFound",
            "BrokerMatchNotFound",
            "InsuredFeinRequired",
            "FirstPaymentDueRequired",
            "AccountDoesNotExist",
            "InvalidPaymentMethod",
            "ElectronicPaymentProcessingNotConfigured",
            "AccountBillingInformationRequired",
            "PaymentServiceError",
            "EmailAddressRequired",
            "InsuredPotentialDuplicatesFound",
            "InsuredPotentialRenewalFound",
            "InvalidPaymentAmount",
            "CreditCardPaymentAmountExceedsLimitPerTransaction",
            "CheckNumberRequired",
            "PaymentNotAllowedOnClosedOrFlatCancelledAccount",
            "CancelTermsNotFound",
            "InsuredRiskAddress1Required",
            "InsuredRiskCityRequired",
            "InsuredRiskStateRequired",
            "InsuredRiskPostalCodeRequired",
            "ElectronicPaymentNotSupported",
            "OriginationStateRequiredForStateForLaws",
            "InsuredStateRequiredForStateForLaws",
            "InsuredRiskStateRequiredForStateForLaws",
            "AgencyStateRequiredForStateForLaws",
            "CannotSpecifyOriginationStateForAPOrEndorsements",
            "CreditCardPaymentAmountExceedsLimitPerMonth",
            "AgencyUserRequired",
            "UserNotAssignedToTerritory",
            "InvalidTerritoryCode",
            "InvalidUserPassword",
            "QuoteNumberAlreadyUsed",
            "QuoteNumberAlreadyActivated",
            "QuoteCalculationError",
            "QuoteActivationError",
            "QuoteNumberAlreadyAuthorizeRequested",
            "QuoteNumberAlreadyAuthorized",
            "QuoteAuthorizationError",
            "QuoteActivationValidationError",
            "BillingInformationValidationError",
            "QuoteAlreadyLockedError",
            "QuoteReadOnlyError",
            "QuoteDoesNotExistError",
            "InvalidConvenienceFeeFlat",
            "ConfirmationNumberRequired",
            "InvalidAccountAddonProductId",
            "DuplicateAgencyFound",
            "InvalidNAICCode",
            "InsuredInformationRequired",
            "InvalidCountryCode",
            "InvalidStateForCountryCode",
            "InvalidRequestedViewCode",
            "DuplicateGeneralAgencyFound",
            "InvalidExpirationDate",
            "FinanceAgreementCannotBeViewed",
            "UserPermissionError",
            "NotSupportedError",
            "NotImplemented",
            "UserAuthenticationError",
            "UndefinedSystemError",
        ]
    ]
    Description: Optional[str]
    Message: Optional[str]
    Severity: Optional[
        Literal[
            "Unspecified",
            "Minor",
            "Major",
            "Fatal",
        ]
    ]


class ArrayOfErrorDTO(Base):
    Error: list[ErrorDTO]


class QuoteResponseDTO(Base):
    """
    If subclassing QuoteResponseDTO, also subclass Connector with this snippet:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["QuoteResponse"] = QuoteResponseDTO  # 🚨 where QuoteResponseDTO points to *your* class of course
            return classes
    """

    QuoteID: Optional[int]
    ImportID: Optional[int]
    Errors: Optional[ArrayOfErrorDTO]
    RedirectURL: Optional[str]
    ImporterKey: Optional[str]
    Quote: Optional[QuoteDTO]


class Data(Base):
    """
    If subclassing Data, also override get_classes() when you subclass Connector, like so:
        @classmethod
        def get_classes(cls):
            classes = super().get_classes()
            # 📝 along with any other classes you're changing here...
            classes["Data"] = Data  # 🚨 where Data points to *your* class of course
            return classes
    """

    quote: qt.Quote
    quote_request: Optional[QuoteDTO]
    quote_response: Optional[QuoteResponseDTO]
    headers: Optional[AuthHeaderDTO]
    agreement_url: Optional[str]

    @classmethod
    async def from_quote(cls, obj: qt.Quote):
        logger.info(obj)
        quote_class = cls.get_classes()["Quote"]
        header_class = cls.get_classes()["AuthHeader"]
        d = {}
        d["quote"] = obj
        d["quote_request"] = await quote_class.from_quote(obj)
        d["headers"] = await header_class.from_quote(obj)
        return cls(**d)

    def for_lake(self):
        result = self.dict()
        result.pop("headers", None)
        return result

    @property
    def quote_request_params(self) -> dict:
        return {
            "q": self.quote_request.for_xml(),
            "replaceExisting": (self.quote_request.QuoteNumber is not None)
            or xsd.SkipValue,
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
        classes = super().get_classes()
        classes["Quote"] = QuoteDTO
        classes["AuthHeader"] = AuthHeaderDTO
        return classes


class Connector:
    data: Optional[Data]

    def __init__(self, data: Data = None):
        self.data = data
        domain = (
            "uatx5.vertafore.com"
            if self.data.quote.parameters.provider_short_name == "capital"
            and os.environ.get("ENV") != "stg"
            else "secure.financepro.net"
        )
        self.url = f"https://{domain}/financepro/webservices/QuoteService.asmx?wsdl"
        self.patch = PatchXml()
        self.client = AsyncClient(wsdl=self.url, plugins=[self.patch])
        self.service_values = {"bind": "QuoteService", "to": "QuoteServiceSoap12"}
        self.service = self.client.bind(
            self.service_values["bind"], self.service_values["to"]
        )
        return

    @classmethod
    async def from_quote(cls, obj: qt.Quote):
        data_class = cls.get_classes()["Data"]
        data = await data_class.from_quote(obj)
        return cls.from_data_object(data)

    @classmethod
    def from_data_object(cls, obj: Data):
        return cls(data=obj)

    def get_quote_request_xml(self) -> str:
        """
        View the content of the quote request XML message going out.
        For debugging.
        """
        logger.info(self.data.quote_request_params)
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
        quote_response_class = type(self).get_classes()["QuoteResponse"]
        await self.to_lake("SubmitQuote", "request")
        # with open(
        #     Path(__file__).parents[5] / "logs" / f"{self.data.quote.uid}_request.xml",
        #     "w+",
        # ) as f:
        #     f.write(self.get_quote_request_xml())
        start_time = time.time()
        # Normally arround 1.301990032196045
        try:
            response_message = await self.service.SubmitQuote(
                **self.data.quote_request_params
            )
        except Exception as e:
            # Specifically log which provider we are dealing with and then bass the exception up the chain
            logger.error(
                f"Error with provider {self.data.quote.parameters.provider_short_name}"
            )
            raise e
        end_time = time.time()
        logger.info(
            f"🕰️ Time to retrieve quote request from FinancePro {end_time - start_time} seconds"
        )
        response_dict = helpers.serialize_object(response_message)
        # with open(
        #     Path(__file__).parents[5] / "logs" / f"{self.data.quote.uid}_response.json",
        #     "w+",
        # ) as f:
        #     json.dump(response_dict, f, cls=base.FixJSON, indent=4)
        self.data.quote_response = quote_response_class(**response_dict)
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

    async def update_object(self, q: qt.Quote):
        # start verified; update if something needs verification; set at end
        verified = True
        q.please_verify = None

        # TODO!! SOON what happens if a quote is declined?
        # TODO!! SOON how will I handle errors if any arise?
        # (hopefully we'll have sorted out things that cause errors *proactively*)
        incoming = self.data.quote_response.Quote
        updates = {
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
            updates["fees"] = [
                fee.ApplicationLevelFeeQuote.from_fee(fee_amount)
                for fee_amount in q.parent.fees
            ]
        q.quote_terms = qt.QuoteTerms(**updates)
        if self.data.agreement_url:
            if q.agreements:
                q.agreements.unsigned = self.data.agreement_url
                if q.agreements.signed:
                    q.agreements.signed = None
            else:
                q.agreements_refreshed = False
        q.external_identifiers = {
            "ImportID": self.data.quote_response.ImportID,
            "QuoteID": self.data.quote_response.QuoteID,
            "QuoteNumber": self.data.quote_response.Quote.QuoteNumber,
        }
        for response_policy in self.data.quote_response.Quote.Policies.Policy:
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
            if request_policy.defaulted and len(request_policy.defaulted):
                verified = False
                if not q.please_verify:
                    q.please_verify = {}
                endpoint = f"/policy/{uid}"
                q.please_verify[endpoint] = request_policy.defaulted
        q.refreshed = True
        q.verified = verified
        q.accepted = False
        q._synced_with_db = False

        # if a new agency SearchCode comes in that we didn't have before,
        # add it to the database!
        if incoming.Agency.SearchCode and not self.data.quote_request.Agency.SearchCode:
            await update_agency_search_code(
                q.parent.agency_uid,
                self.data.quote.parameters.provider_short_name,
                incoming.Agency.SearchCode,
            )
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

    @classmethod
    def get_classes(cls):
        classes = {"Data": Data, "QuoteResponse": QuoteResponseDTO}
        return classes


async def update_agency_search_code(
    agency_uid: str, provider_short_name: str, search_code: str
):
    dbUtil = await db.DatabaseUtil.create()
    async with dbUtil.pool.connection() as connection:
        async with connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                """
                insert into mapping.provider_agency (
                      provider_uid
                    , agency_uid
                    , agency_creds
                )
                select provider_uid
                    , %(agency_uid)s as agency_uid
                    , %(agency_creds)s as agency_creds
                from reference.provider
                where short_name = %(provider_short_name)s;
                """,
                {
                    "agency_uid": agency_uid,
                    "provider_short_name": provider_short_name,
                    "agency_creds": json.dumps({"SearchCode": search_code}),
                },
            )
    return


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
