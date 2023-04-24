from typing import Optional
from app.utils import address

from app.utils.io import PavoBase
from app.utils.models import Contact


class IntermediaryRequestDTO(PavoBase):
    uid: Optional[str]
    name: Optional[str]
    addresses: Optional[address.EntityAddresses]
    contact: Optional[Contact]
    placement: Optional[int] = 1  # numbering starts from the agent
