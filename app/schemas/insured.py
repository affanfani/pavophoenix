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



class UpdateInsuredDTO(BaseDTO):
    insured_uid: Optional[str] = None
    insured_name: Optional[str] = None
    address1: Optional[str] = None
    address2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip: Optional[str] = None
    contact_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
