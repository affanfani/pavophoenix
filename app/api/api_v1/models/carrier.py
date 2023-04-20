from typing import Optional
from app.utils.io import PavoBase
from pydantic import PrivateAttr
from app.utils import address


class NewCarrierDTO(PavoBase):
    name: str
    naicCode: str
    address: address.Address


class ResponseCarrierDTO(PavoBase):
    uid: str
    name: str
    naicCode: Optional[str]  # not making naicCode required for now
    address: address.Address


# Even though we could just extend the DTO in this case, I think it's better to
# have a separate class for the model. This way we can add additional fields
class Carrier(PavoBase):
    name: str
    naicCode: str
    address: address.Address
    _uid: Optional[str] = PrivateAttr()
    # TODO this wasn't optional for some reason, Benjamin I made it optional but please review

    @property
    def uid(self):
        return self._uid


def map_new_carrier_dto_to_carrier(dto: NewCarrierDTO) -> Carrier:
    return Carrier(
        name=dto.name,
        naicCode=dto.naicCode,
        address=dto.address,
    )


def map_carrier_to_response_carrier_dto(carrier: Carrier) -> ResponseCarrierDTO:
    return ResponseCarrierDTO(
        uid=carrier.uid,
        name=carrier.name,
        naicCode=carrier.naicCode,
        address=carrier.address,
    )
