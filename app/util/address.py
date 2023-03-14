from enum import Enum
from typing import Optional
from pydantic import BaseModel, PrivateAttr


class GeoState(str, Enum):
    AL = "AL"  # Alabama
    AK = "AK"  # Alaska
    AZ = "AZ"  # Arizona
    AR = "AR"  # Arkansas
    AS = "AS"  # American Samoa  # TODO: supported?
    CA = "CA"  # California
    CO = "CO"  # Colorado
    CT = "CT"  # Connecticut
    DE = "DE"  # Delaware
    DC = "DC"  # District of Columbia
    FL = "FL"  # Florida
    GA = "GA"  # Georgia
    GU = "GU"  # Guam  # TODO: supported?
    HI = "HI"  # Hawaii
    ID = "ID"  # Idaho
    IL = "IL"  # Illinois
    IN = "IN"  # Indiana
    IA = "IA"  # Iowa
    KS = "KS"  # Kansas
    KY = "KY"  # Kentucky
    LA = "LA"  # Louisiana
    ME = "ME"  # Maine
    MD = "MD"  # Maryland
    MA = "MA"  # Massachusetts
    MI = "MI"  # Michigan
    MN = "MN"  # Minnesota
    MS = "MS"  # Mississippi
    MO = "MO"  # Missouri
    MT = "MT"  # Montana
    NE = "NE"  # Nebraska
    NV = "NV"  # Nevada
    NH = "NH"  # New Hampshire
    NJ = "NJ"  # New Jersey
    NM = "NM"  # New Mexico
    NY = "NY"  # New York
    NC = "NC"  # North Carolina
    ND = "ND"  # North Dakota
    MP = "MP"  # Northern Mariana Islands  # TODO: supported?
    OH = "OH"  # Ohio
    OK = "OK"  # Oklahoma
    OR = "OR"  # Oregon
    PA = "PA"  # Pennsylvania
    PR = "PR"  # Puerto Rico  # TODO: supported?
    RI = "RI"  # Rhode Island
    SC = "SC"  # South Carolina
    SD = "SD"  # South Dakota
    TN = "TN"  # Tennessee
    TX = "TX"  # Texas
    TT = "TT"  # Trust Territories  # TODO: supported?
    UT = "UT"  # Utah
    VT = "VT"  # Vermont
    VA = "VA"  # Virginia
    VI = "VI"  # Virgin Islands  # TODO: supported?
    WA = "WA"  # Washington
    WV = "WV"  # West Virginia
    WI = "WI"  # Wisconsin
    WY = "WY"  # Wyoming

    # TODO: temporary workaround till we have libpostal in production
    @property
    def full_name(self) -> str:
        return state_names[self.value]


class Address(BaseModel):
    address1: str
    address2: Optional[str] = None
    city: str
    state: GeoState
    zip: str
    _expanded: str = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        try:
            from postal.expand import expand_address

            # libpostal's first answer is far from perfect;
            # for "709 S. Harbor City Boulevard, Ste 400, Melbourne, FL, 32901",
            # we get "709 san harbor city boulevard suite 400 melbourne flat 32901".
            # using the full state name helps some.
            # but generally speaking this is not for accuracy so much as for DB standardization.
            one_line = (
                f"{self.address1}, "
                + ("" if self.address2 is None else f"{self.address2}, ")
                + f"{self.city}, {self.state.full_name}, {self.zip}"
            )
            self._expanded = expand_address(one_line)
        except:
            # TODO: temporary workaround till we have libpostal in production
            one_line = (
                f"{self.address1} "
                + ("" if self.address2 is None else f"{self.address2} ")
                + f"{self.city} {self.state.full_name} {self.zip}"
            )
            self.expanded = [one_line.replace(".", "").lower()]

    @property
    def expanded(self):
        # list of possible expanded, standardized versions of this address
        # we will always use the first, but *may* check postgres for the full list
        # including zip against this advice: https://www.smarty.com/docs/addresses-have-unique-identifier
        # if zip changes I think we may want an error :)
        return self._expanded


state_names = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "AS": "American Samoa",  # TODO: supported?
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "GU": "Guam",  # TODO: supported?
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
    "MP": "Northern Mariana Islands",  # TODO: supported?
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "PR": "Puerto Rico",  # TODO: supported?
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "TT": "Trust Territories",  # TODO: supported?
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "VI": "Virgin Islands",  # TODO: supported?
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}
