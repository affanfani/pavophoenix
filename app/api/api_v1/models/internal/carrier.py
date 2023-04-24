from typing import Optional
from pydantic import PrivateAttr
from .. import base, address


class CarrierDTO(base.PavoBase):
    uid: Optional[str]
    name: str
    naicCode: str
    addresses: address.EntityAddresses


class NewCarrier(base.PavoBase):
    """
    Apparently this is imported a bunch of places as internal.NewCarrier.NewCarrier.
    I'm not sure what to do with it so I'm putting something here.
    """

    pass
