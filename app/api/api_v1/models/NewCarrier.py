from app.utils.io import PavoBase
from pydantic import PrivateAttr
from app.utils import address


class NewCarrier(PavoBase):
    name: str
    naicCode: str
    address: address.Address
    _uid: str = PrivateAttr()

    @property
    def uid(self):
        return self._uid
