from typing import Optional

from pydantic import PrivateAttr
from .internal import base, address, contact

# # class NewAgency(base.PavoBase):
# #     name: str
# #     addresses: address.EntityAddresses
# #     contact: ReachableContact
# #     generalAgency: Optional[str]
# #     _uid: str = PrivateAttr()

# #     @property
# #     def uid(self):
# #         return self._uid


class AgencyForXML(base.PavoBase):
    name: str
    addresses: address.EntityAddresses
    contact: contact.ReachableContact
    uid: str
