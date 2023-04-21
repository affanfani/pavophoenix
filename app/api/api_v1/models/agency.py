from typing import Optional

from pydantic import PrivateAttr
from app.utils import address
from app.utils.io import PavoBase
from app.utils.models import ReachableContact


class Agency(PavoBase):
    name: str
    addresses: address.EntityAddresses
    contact: ReachableContact
    generalAgency: Optional[str]
    _uid: str = PrivateAttr()

    @property
    def uid(self):
        return self._uid


class ResponseAgency(PavoBase):
    uid: str
    name: str
    addresses: address.EntityAddresses
    contact: ReachableContact
    generalAgency: Optional[str]

    @classmethod
    def create_response(cls, obj):
        print("try response")
        print(obj.dict())
        d = obj.dict()
        d["uid"] = obj.uid
        return cls(**d)
