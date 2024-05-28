from typing import Optional
from .base import BaseDTO

class AddressDTO(BaseDTO):
    address_uid: Optional[str] = None
    address1: str
    address2: Optional[str] = None
    city: str
    state: str
    zip: str