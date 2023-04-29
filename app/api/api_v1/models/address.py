from enum import Enum
from typing import Optional, Any
from pydantic import Field, validator
from postal.expand import expand_address
from . import base

# JONAH I did a bulk copy from my earlier refactoring
# I'll try to add in some commenting as I go
# for example, I think it's important we do some validating on the state
# I don't want anyone including Florida instead of FL for example
# using a string enumeration seemed like the easiest way to do that


class GeoState(str, Enum):
    # NOTE 6 abbreviations are rare and unlikely (some more so than others)
    # but Katie said provisionally let's include them:
    # AS: American Samoa
    # GU: Guam
    # MP: Northern Mariana Islands
    # PR: Puerto Rico
    # TT: Trust Territories (e.g. US military bases)
    # VI: Virgin Islands
    AL = "AL"
    AK = "AK"
    AZ = "AZ"
    AR = "AR"
    AS = "AS"
    CA = "CA"
    CO = "CO"
    CT = "CT"
    DE = "DE"
    DC = "DC"
    FL = "FL"
    GA = "GA"
    GU = "GU"
    HI = "HI"
    ID = "ID"
    IL = "IL"
    IN = "IN"
    IA = "IA"
    KS = "KS"
    KY = "KY"
    LA = "LA"
    ME = "ME"
    MD = "MD"
    MA = "MA"
    MI = "MI"
    MN = "MN"
    MS = "MS"
    MO = "MO"
    MT = "MT"
    NE = "NE"
    NV = "NV"
    NH = "NH"
    NJ = "NJ"
    NM = "NM"
    NY = "NY"
    NC = "NC"
    ND = "ND"
    MP = "MP"
    OH = "OH"
    OK = "OK"
    OR = "OR"
    PA = "PA"
    PR = "PR"
    RI = "RI"
    SC = "SC"
    SD = "SD"
    TN = "TN"
    TX = "TX"
    TT = "TT"
    UT = "UT"
    VT = "VT"
    VA = "VA"
    VI = "VI"
    WA = "WA"
    WV = "WV"
    WI = "WI"
    WY = "WY"

    @property
    def full_name(self) -> str:
        state_names = {
            "AL": "Alabama",
            "AK": "Alaska",
            "AZ": "Arizona",
            "AR": "Arkansas",
            "AS": "American Samoa",
            "CA": "California",
            "CO": "Colorado",
            "CT": "Connecticut",
            "DE": "Delaware",
            "DC": "District of Columbia",
            "FL": "Florida",
            "GA": "Georgia",
            "GU": "Guam",
            "HI": "Hawaii",
            "ID": "Idaho",
            "IL": "Illinois",
            "IN": "Indiana",
            "IA": "Iowa",
            "KS": "Kansas",
            "KY": "Kentucky",
            "LA": "Louisiana",
            "ME": "Maine",
            "MD": "Maryland",
            "MA": "Massachusetts",
            "MI": "Michigan",
            "MN": "Minnesota",
            "MS": "Mississippi",
            "MO": "Missouri",
            "MT": "Montana",
            "NE": "Nebraska",
            "NV": "Nevada",
            "NH": "New Hampshire",
            "NJ": "New Jersey",
            "NM": "New Mexico",
            "NY": "New York",
            "NC": "North Carolina",
            "ND": "North Dakota",
            "MP": "Northern Mariana Islands",
            "OH": "Ohio",
            "OK": "Oklahoma",
            "OR": "Oregon",
            "PA": "Pennsylvania",
            "PR": "Puerto Rico",
            "RI": "Rhode Island",
            "SC": "South Carolina",
            "SD": "South Dakota",
            "TN": "Tennessee",
            "TX": "Texas",
            "TT": "Trust Territories",
            "UT": "Utah",
            "VT": "Vermont",
            "VA": "Virginia",
            "VI": "Virgin Islands",
            "WA": "Washington",
            "WV": "West Virginia",
            "WI": "Wisconsin",
            "WY": "Wyoming",
        }
        return state_names[self.value]


class BaseAddress(base.PavoBase):
    address1: str
    address2: Optional[str] = None
    city: str
    state: GeoState
    zip: str


class AddressDTO(BaseAddress):
    # JONAH feel free to convince me on addresses having actual UIDs
    # to me, a UID means it also has its own place in the database
    # I just don't know that we need that for addresses?
    # they feel... messier than that
    # maybe if an address always represented a physical location, I could see that
    # not sure, you tell me
    # anyway if they *don't*, the request and response are the same
    # but of course feel free to make two classes just for consistency
    pass


class Address(BaseAddress):
    # JONAH honestly to me the canonical form of an address does some of the legwork of a UID
    # between the canonical form and the zip
    # I did some reading and zip codes sometimes change, so I kept these separate
    # also sometimes we might want to match on just one or just the other

    # canonical is an expanded, normalized version of this address
    # we simply use the first one returned by `libpostal`
    # leaving zip out, on this advice: https://www.smarty.com/docs/addresses-have-unique-identifier
    # and also because we will keep zip separately to use in matching logic
    canonical: Optional[str]

    @classmethod
    def from_dto(cls, obj: AddressDTO):
        # NOTE libpostal's first answer is far from perfect;
        # for "709 S. Harbor City Boulevard, Ste 400, Melbourne, FL, 32901",
        # we get "709 san harbor city boulevard suite 400 melbourne flat 32901".
        # using the full state name helps some.
        # but generally speaking this field is not for accuracy so much as for DB standardization anyway.
        one_line = (
            f"{obj.address1}, "
            + ("" if obj.address2 is None else f"{obj.address2}, ")
            + f"{obj.city}, {obj.state.full_name}"
        )
        canonical = expand_address(one_line)[0]
        result = cls(**obj.dict(), canonical=canonical)
        return result

    def to_dto(self) -> AddressDTO:
        # JONAH I switched this from a class method to a mnethod of an instantiated object
        # BaseModel automatically ignores any unnecessary keyword arguments (canonical)
        return AddressDTO(**self.dict())


class AddressesDTO(base.PavoBase):
    business: AddressDTO
    mailing: Optional[AddressDTO]


class InsuredAddressesRequestDTO(AddressesDTO):
    risk_matches_business_address: bool = Field(alias="riskMatchesBusinessAddress")
    risk: Optional[AddressDTO]

    def __init__(self, **data):
        # TODO CLEANING consider how to do multi-field validation nicely
        # the way I was doing validation was not working here
        # the `values` argument only includes fields that have already been validated
        # https://docs.pydantic.dev/usage/validators/
        super().__init__(**data)
        if not self.risk_matches_business_address and not self.risk:
            raise ValueError(
                "if insured risk address does not match business address, "
                "risk address must be specified"
            )
        if self.risk_matches_business_address:
            # NOTE if riskMatchesBusinessAddress=True,
            # any risk address specified is ignored
            self.risk = None


class InsuredAddressesResponseDTO(AddressesDTO):
    # no validators needed on response, so splitting this out
    risk_matches_business_address: Optional[bool] = Field(
        alias="riskMatchesBusinessAddress"
    )
    risk: Optional[AddressDTO]


class Addresses(base.PavoBase):
    business: Optional[Address]
    mailing: Optional[Address]

    @classmethod
    def from_dto(cls, obj: AddressesDTO):
        d = obj.dict()
        # I'm not a big fan of the dict1.update(dict2) formulation
        # unless it's utterly simple of course
        # to me this is more readable
        for address_type in ["business", "mailing"]:
            if address_type in d:
                address = getattr(obj, address_type)
                d[address_type] = Address.from_dto(address)
        result = cls(**d)
        return result

    def to_dto(self) -> AddressesDTO:
        # BaseModel automatically ignores any unnecessary keyword arguments (i.e. "canonical" here)
        return AddressesDTO(**self.dict())

    def to_record(self) -> Any:
        # "addresses" objects are saved to the database as a JSON string
        return self.json()


class InsuredAddresses(Addresses):
    # note that saveable is inherited from Addresses
    risk_matches_business_address: Optional[bool]
    risk: Optional[Address]

    @classmethod
    def from_dto(cls, obj: InsuredAddressesRequestDTO):
        d = obj.dict()
        # I'm not a big fan of the dict1.update(dict2) formulation
        # unless it's utterly simple of course
        # to me this is more readable
        # NOTE the addition of "risk" in this line
        for address_type in ["business", "mailing", "risk"]:
            if address_type in d:
                address = getattr(obj, address_type)
                d[address_type] = Address.from_dto(address)
        result = cls(**d)
        return result

    def to_dto(self) -> InsuredAddressesResponseDTO:
        # BaseModel automatically ignores any unnecessary keyword arguments (i.e. "canonical" here)
        return InsuredAddressesResponseDTO(**self.dict())
