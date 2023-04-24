from typing import Optional

from pydantic import PrivateAttr
from app.utils import address
from app.utils.io import PavoBase
from app.utils.models import ReachableContact


# # class NewAgency(PavoBase):
# #     name: str
# #     addresses: address.EntityAddresses
# #     contact: ReachableContact
# #     generalAgency: Optional[str]
# #     _uid: str = PrivateAttr()

# #     @property
# #     def uid(self):
# #         return self._uid


class AgencyForXML(PavoBase):
    name: str
    addresses: address.EntityAddresses
    contact: ReachableContact
    uid: str
