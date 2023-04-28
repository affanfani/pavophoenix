# NOTE all files in this directory should implement Connector
from .. import quote as qt
from ..systems import fp


# NOTE if you need to change any default FinancePro translator classes,
# subclass them here, and add them to the `classes` dictionary as shown below.
class QuoteDTO(fp.QuoteDTO):
    pass


classes = fp.Classes(Quote=QuoteDTO)


class Connector(fp.Connector):
    """
    You should not need to change this class definition,
    but you are free to do so.
    """

    @classmethod
    async def from_quote(cls, obj: qt.Quote, classes=classes, **kwargs):
        return await super().from_quote(obj, classes, **kwargs)
