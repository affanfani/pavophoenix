from . import base


class QuoteParameters(base.PavoBase):
    provider_short_name: str
    # may have more parameters in the future
    # like down payment percentage
    # or number of payments
