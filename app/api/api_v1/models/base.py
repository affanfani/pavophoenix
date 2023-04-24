from datetime import date, datetime
from decimal import Decimal
from json import JSONEncoder
from typing import Any
from pydantic import BaseModel


class PavoBase(BaseModel):
    """
    A Pydantic BaseModel class with an overridden dict method that excludes None values in the response.
    """

    # see https://github.com/tiangolo/fastapi/issues/3314#issuecomment-1399164161
    # decorator solution below didn't do the trick, perhaps because the models are so nested
    # https://github.com/tiangolo/fastapi/issues/3314#issuecomment-1003083891
    def dict(self, *args, **kwargs) -> dict[str, Any]:
        """
        Override the default dict method to exclude None values in the response
        """
        kwargs.pop("exclude_none", None)
        return super().dict(*args, exclude_none=True, **kwargs)

    def __record_items(self):
        # __x is a private method or attribute
        # I just don't like gumming up my autocomplete TBH
        for k, v in dict(self).items():
            # dict(self) is different from self.dict()
            # dict(self) is a Python built-in and just yields keys and values
            # self.dict() is pydantic and does a deep translation of all nested objects
            if isinstance(v, PavoBase):
                yield k, v.to_record()
            else:
                yield k, v

    def to_record(self) -> Any:
        # JONAH I added this and __record_items
        # I also renamed them from saveable and saveables
        # it's true, sometimes it won't return a record (i.e. addresses, contact),
        # but I think this is cleaner to read and understand
        result = {k: v for k, v in self.__record_items()}
        return result


# FOR REFERENCE on self.to_record() above:
# for objects like contact and addresses we use self.json() (see those classes for examples)
# if that does not work, here is the backup code from my original code
#     import json, decimal, datetime
#     class DBEncoder(json.JSONEncoder):
#         # https://stackoverflow.com/a/3885198
#         def default(self, o):
#             if isinstance(o, decimal.Decimal) or isinstance(o, datetime.date):
#                 return str(o)
#             return json.JSONEncoder.default(self, o)
# and then instead of self.json()...
#     json.dumps(self, cls=DBEncoder)


class FixJSON(JSONEncoder):
    """
    JSONEncoder subclass that provides a custom default method to convert decimal and datetime objects to floats and strings, respectively.
    """

    # JONAH to render something as JSON if it has weird shit like datetimes and decimals,
    # if you can't use model.json() (or it doesn't fit the purpose)
    # try json.dumps(thing, indent=4, cls=FixJSON)
    # if there are other classes that are tripping you up, follow the pattern below to add them here!
    def default(self, obj):
        if isinstance(obj, Decimal):
            # OK for now
            return str(obj)
        if isinstance(obj, date):
            return str(obj)
        if isinstance(obj, datetime):
            # consider other ways to render date as a string (and whether to include time zones, etc.)
            # this will do for now
            return str(obj)
        return JSONEncoder.default(self, obj)
