from .base import BaseDTO
from typing import Optional

from .address import AddressDTO
from .contact import ContactDTO

class InsuredAddressesDTO(BaseDTO):
    business: AddressDTO
    mailing: Optional[AddressDTO] = None
    risk: Optional[AddressDTO] = None
    risk_matches_business_address: Optional[bool] = None

class InsuredDTO(BaseDTO):
    name: str
    dba: Optional[str] = None
    addresses: InsuredAddressesDTO
    contact: ContactDTO
