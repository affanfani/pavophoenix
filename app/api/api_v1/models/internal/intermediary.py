from typing import Optional
from .. import base, address, contact


class IntermediaryRequestDTO(base.PavoBase):
    uid: Optional[str]
    name: Optional[str]
    addresses: Optional[address.EntityAddresses]
    contact: Optional[contact.Contact]
    placement: Optional[int] = 1  # numbering starts from the agent
