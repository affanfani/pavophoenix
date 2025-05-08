from pydantic import EmailStr, Field
from .base import BaseDTO

from typing import Optional
from .address import AddressDTO

class ContactDTO(BaseDTO):
    contact_uid: Optional[str] = None
    name: str
    email: Optional[EmailStr] = Field(..., alias="email")
    phone: str
    fax: Optional[str] = None
    address: Optional[AddressDTO] = None