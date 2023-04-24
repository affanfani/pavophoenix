# # NOTE application classes might be refactored in the future
# # to include a BaseApplication superclass
# # but currently most if not all fields vary slightly from one class to the next
# from typing import Literal, Optional

# from pydantic import PrivateAttr

# from app.utils.io import PavoBase
# from app.utils.models import (
#     NewPolicy,
#     RequestCarrier,
#     RequestInsured,
#     RequestIntermediary,
# )


# class NewApplication(PavoBase):
#     partner: Optional[str]  # we may have some free-floating agencies later
#     agency: str
#     type: Literal["Commercial", "Personal"]
#     insured: RequestInsured
#     carrier: Optional[RequestCarrier]
#     intermediaries: Optional[list[RequestIntermediary]]
#     policies: list[NewPolicy]
#     _uid: Optional[str] = PrivateAttr()
#     _partner_uid: Optional[str] = PrivateAttr()
#     _ga: Optional[str] = PrivateAttr()
#     _pleaseVerify: Optional[dict] = PrivateAttr()

#     @property
#     def uid(self):
#         return self._uid

#     @property
#     def partner_uid(self):
#         return self._partner_uid

#     @property
#     def ga(self):
#         return self._ga

#     @property
#     def pleaseVerify(self):
#         return self._pleaseVerify
