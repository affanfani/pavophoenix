from typing import Optional
from pydantic import PrivateAttr
from app.utils import address
from .. import base


class CarrierDTO(base.PavoBase):
    uid: Optional[str]
    name: str
    naicCode: str
    addresses: address.EntityAddresses
