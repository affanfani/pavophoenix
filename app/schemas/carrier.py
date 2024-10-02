from .base import BaseDTO
from typing import Optional

from .address import AddressDTO

class CarrierDTO(BaseDTO):
    uid: str
    name: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None