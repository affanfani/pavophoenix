from pydantic import PrivateAttr

from app.utils.models import BaseGeneralAgency


class NewGeneralAgencyInboundDto:
    def __init__(self, name: str, address: dict, contact: dict, shortName: str):
        self.name = name
        self.address = address
        self.contact = contact
        self.shortName = shortName


class NewGeneralAgencyOutboundDto:
    def __init__(
        self, uid: str, name: str, address: dict, contact: dict, shortName: str
    ):
        self.uid = uid
        self.name = name
        self.address = address
        self.contact = contact
        self.shortName = shortName


class GeneralAgency(BaseGeneralAgency):
    _uid: str = PrivateAttr()

    @property
    def uid(self):
        return self._uid
