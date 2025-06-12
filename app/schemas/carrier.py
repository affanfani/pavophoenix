from .base import BaseDTO
from typing import Optional, List
from pydantic import BaseModel
from .address import AddressDTO

class CarrierDTO(BaseDTO):
    uid: str
    name: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None

class CarriersDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    placement: Optional[int] = None
    city: Optional[str] = None
    state: Optional[str] = None
    address: Optional[AddressDTO] = None


class CarrierRequestDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    limit: Optional[int] = 1000
    offset: Optional[int] = 0
    count: Optional[bool] = False

class CarrierApprovalRequestDTO(BaseModel):
    approved: bool

class ApprovalBody(BaseModel):
    approved: int
    
class CarriersEditRequestDTO(BaseDTO):
    uid: Optional[str] = None
    name: Optional[str] = None
    limit: Optional[int] = 1000
    offset: Optional[int] = 0
    count: Optional[bool] = False
    policy_uids: Optional[List[str]] = None    