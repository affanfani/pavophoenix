from typing import Optional
from app.utils.io import PavoBase
from pydantic import PrivateAttr
from app.utils import address


class CarrierDTO(PavoBase):
    uid: Optional[str]
    name: str
    naicCode: str
    addresses: address.EntityAddresses
