from enum import Enum
from typing import Optional, Any
from pydantic import Field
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


class AddressDTO(BaseAddress, base.DTO):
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
    # TODO ripe for refactoring
    # at one point we kept canonical forms of addresses, for the purpose of address matching
    # this was because we assumed we would need to help users select, say, intermediaries like Risk Placement Services - Long Island
    # and to do that we might need to introduce complex matching logic on both name and address
    # and to do *that* it would help to have standard address forms
    # furthermore, we did not need to validate that they were *actual addresses* (using, e.g. SmartyStreets)
    # for example what would we do if SmartyStreets said it was invalid? who would build out those parts of the flow chart? 😳
    # so we used a library called `libpostal` to create imperfect standardized forms
    # TLDR we slimmed all of that down and do not even keep addresses for those entities now!
    # previously, we added a canonical address each time we read it in from DTO to internal object
    # we no longer do that... so we no longer even need this class, let alone its methods
    # BUT now is not the time to rip that out throughout the code base, so we're simply paring down here
    @classmethod
    def from_dto(cls, obj: AddressDTO):
        result = cls(**obj.dict())
        return result

    def to_dto(self) -> AddressDTO:
        return AddressDTO(**self.dict())


class AddressesDTO(base.DTO):
    business: AddressDTO
    mailing: Optional[AddressDTO]


class InsuredAddressesRequestDTO(AddressesDTO):
    risk_matches_business_address: bool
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
        return AddressesDTO(**self.dict())

    def to_record(self) -> str:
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
        return InsuredAddressesResponseDTO(**self.dict())
