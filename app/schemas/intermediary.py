import decimal

from app.schemas.address import AddressDTO

from .base import BaseDTO
from typing import Optional, Literal

class IntermediaryDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    placement: Optional[int] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None