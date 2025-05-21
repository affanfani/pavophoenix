from app.schemas.address import AddressDTO
from pydantic import BaseModel
from .base import BaseDTO
from typing import Optional


class IntermediaryDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    placement: Optional[int] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None


class IntermediaryRequestDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    limit: Optional[int] = 1000
    offset: Optional[int] = 0
    count: Optional[bool] = False

class ApprovalBody(BaseModel):
    approved: int