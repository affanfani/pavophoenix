import json, os, re
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Union, Generator, Optional, Literal
from pathlib import Path  # used in commented code, for logging locally

from pydantic import BaseModel
from lxml import etree
from zeep import Plugin
from zeep.xsd import SkipValue
from aws_lambda_powertools import Metrics, Logger, Tracer

# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))
metrics = Metrics()


def snake_to_camel(snake_str: str) -> str:
    """
    Take a string in snake_case and convert it to camelCase.
    Will not work for dunder or sunder variable names.
    """
    components = snake_str.split("_")
    # simply capitalize the first letter of each component except the first one
    return "".join(__camel_generator(components))


class PavoBase(BaseModel):
    """
    A Pydantic BaseModel class with an overridden dict method that excludes None values in the response.
    """

    def __init__(self, **data):
        if os.environ.get("VERBOSE", "False") == "True":
            log(
                f"validating {type(self).__name__}: {json.dumps(data, cls=FixJSON, indent=4)}"
            )
        super().__init__(**data)
        if os.environ.get("VERBOSE", "False") == "True":
            log(f"validated {type(self).__name__}: {self.json(indent=4)}")

    def dict(self, *args, **kwargs) -> dict[str, Any]:
        """
        Override the default dict method to exclude None values in the response
        """
        # see https://github.com/tiangolo/fastapi/issues/3314#issuecomment-1399164161
        # decorator solution below didn't do the trick, perhaps because the models are so nested
        # https://github.com/tiangolo/fastapi/issues/3314#issuecomment-1003083891
        kwargs.pop("exclude_none", None)
        return super().dict(*args, exclude_none=True, **kwargs)

    def to_record(self) -> Union[dict, str]:
        # NOTE do not try type hinting with dict[str, Any]
        # Python will balk that dict is a function and is not subscriptable
        # since after all it's defined above
        """
        Create a dictionary out of this object,
        and hammer it into a format suitable for storage.
        Many subclasses will need to override this; some will not.
        Sometimes a class is always stored as a JSON string in a Postgres field (e.g. addresses, contact).
        In those cases `to_record()` will in fact yield a string instead of a dictionary.

        **A warning** about the asymmetry of JSON fields in Postgres and psycopg3.
        To put them *in* the database, you have to make them into a JSON string.
        When you pull them *out* of the database, they're miraculously a Python object.
        Usually, we use `obj.to_record()` to create a record that can be inserted *into* the database.
        Usually, we pull something *out* of the database and use it for updating and creating objects.
        It may not work to try `cls.from_record(obj.to_record())`.
        The method will expect a Python object and get a string instead.
        """
        result = dict(self.__record_items())
        return result

    def __record_items(self) -> Generator:
        """
        Generate key-value pairs for `to_record()`.
        """
        # __x is a private method or attribute
        # I just don't like gumming up my autocomplete TBH
        for k, v in dict(self).items():
            # dict(self) is different from self.dict()
            # dict(self) is a Python built-in and just yields keys and values
            # self.dict() is pydantic and does a deep translation of all nested objects
            if isinstance(v, PavoBase):
                yield k, v.to_record()
            elif isinstance(v, list):
                yield k, [item for item in PavoBase.__list_for_json(v)]
            else:
                yield k, v

    @classmethod
    def __list_for_json(cls, obj: list) -> Generator:
        """
        Helper for `__record_items()` for `to_record()`,
        for when the value in question is a list,
        which may have PavoBase elements in it or may not.
        """
        for item in obj:
            if isinstance(item, cls):
                yield item.to_record()
            else:
                yield item


class DTO(PavoBase):
    """
    Makes everything camelCase!
    Without either gumming up our internals or requiring us to specify everywhere.
    Easy to override for a particular field with `my_field: my_type = Field(alias="myAlias")`;
    see https://docs.pydantic.dev/latest/usage/model_config/#alias-precedence

    Thanks to the internet and to Ahmed Nafies:
    https://medium.com/analytics-vidhya/camel-case-models-with-fast-api-and-pydantic-5a8acb6c0eee
    """

    class Config:
        alias_generator = snake_to_camel
        allow_population_by_field_name = True


# FOR REFERENCE on self.to_record() above:
# for objects like contact and addresses we use self.json() (see those classes for examples)
# if that does not work, here is the backup code from my original code
#     import json, decimal, datetime
#     class DBEncoder(json.JSONEncoder):
#         # https://stackoverflow.com/a/3885198
#         def default(self, o):
#             if isinstance(o, decimal.Decimal) or isinstance(o, datetime.date):
#                 return str(o)
#             return json.JSONEncoder.default(self, o)
# and then instead of self.json()...
#     json.dumps(self, cls=DBEncoder)


class XMLBase(PavoBase):
    def for_xml(self):
        # loosely inspired by base.PavoBase.to_record() and pydantic.BaseModel.dict()
        # meant to be used recursively over a sprawling nested object
        # NOTE to use it for a given subclass, all you need to do
        # is populate the list under `def required(self)`
        # with the keys that zeep says cannot be skipped (i.e. they're technically required)
        return dict(self.__xmlish_items())

    def __xmlish_items(self) -> Generator:
        """
        Generate key-value pairs for `for_xml()`.
        """
        for k, v in dict(self).items():
            if v is None:
                if k in self.required:
                    # if it's missing but required for zeep XML validation,
                    # set it to zeep's SkipValue constant,
                    # which was intended for exactly this scenario
                    yield k, SkipValue
                else:
                    # otherwise just skip it
                    # no need to gum up our XML requests
                    continue
            elif isinstance(v, XMLBase):
                yield k, v.for_xml()
            elif isinstance(v, list):
                yield k, list(XMLBase.__list_for_xml(v))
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
            if isinstance(item, XMLBase):
                yield item.for_xml()
            else:
                yield item

    @property
    def required(self):
        return []

    @classmethod
    def get_classes(cls):
        return {}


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


class FixJSON(json.JSONEncoder):
    """
    JSONEncoder subclass that provides a custom default method to convert decimal and datetime objects to floats and strings, respectively.
    """

    # JONAH to render something as JSON if it has weird shit like datetimes and decimals,
    # if you can't use model.json() (or it doesn't fit the purpose)
    # try json.dumps(thing, indent=4, cls=FixJSON)
    # if there are other classes that are tripping you up, follow the pattern below to add them here!
    def default(self, obj):
        if isinstance(obj, PavoBase):
            return obj.dict()
        if isinstance(obj, Decimal):
            # OK for now
            return str(obj)
        if isinstance(obj, date):
            return str(obj)
        if isinstance(obj, datetime):
            # consider other ways to render date as a string (and whether to include time zones, etc.)
            # this will do for now
            return str(obj)
        if obj == SkipValue:
            return None
        return json.JSONEncoder.default(self, obj)


class ImporterErrorDTO(XMLBase):
    """FinancePro SubmitQuote and SettingsManager both use these fields.
    They all have a really long list of error types, and they also share severity levels, so why not write it just once.
    """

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
            "effectiveDateRequired",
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


def __camel_generator(components: list[str]) -> Generator[str, None, None]:
    yield components[0]
    for component in components[1:]:
        if component.upper() in __abbreviations:
            yield component.upper()
        else:
            yield component.title()


__abbreviations = ["UID", "GUID", "ID"]


def log(message):
    if os.environ.get("LOG_TO_CONSOLE", None):
        logger.debug(message)
    # if os.environ.get("LOG_TO_FILE", None):
    #     with open(Path(__file__).parents[4] / "logs" / "ongoing.log", "a") as f:
    #         f.write(f"{datetime.now()}: {message}")
    return
