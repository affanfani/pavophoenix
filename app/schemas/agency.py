from .base import BaseDTO
from typing import Optional
from pydantic import BaseModel
from .address import AddressDTO
from .contact import ContactDTO

class AgencyAddressesDTO(BaseDTO):
    business: AddressDTO
    mailing: Optional[AddressDTO] = None

class AgencyDTO(BaseDTO):
    name: str
    addresses: AgencyAddressesDTO
    contact: ContactDTO

# REQUEST SCHEMAS
# ===================================================================================================

class AgencyRequestDTO(AgencyDTO, BaseDTO):
    referral: Optional[str] = None

class UpdateAgencyDetailsDTO(BaseModel):
    name: str
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    zip: Optional[str]
     
# RESPONSE SCHEMAS
# ===================================================================================================
    
class AgencyResponseDTO(AgencyRequestDTO, BaseDTO):
    agency_uid: str