import re
from json import JSONEncoder
from decimal import Decimal
from datetime import datetime
from zeep import Plugin
from lxml import etree
from pydantic import BaseModel
from typing import Any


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


class FixJSON(JSONEncoder):
    """
    JSONEncoder subclass that provides a custom default method to convert decimal and datetime objects to floats and strings, respectively.
    """

    # not currently used anywhere in production code
    def default(self, obj):
        if isinstance(obj, Decimal):
            # OK for now
            return float(obj)
        if isinstance(obj, datetime):
            # consider other ways to render date as a string (and whether to include time zones, etc.)
            # this will do for now
            return str(obj)
        return JSONEncoder.default(self, obj)


class PatchXml(Plugin):
    """
    A Zeep plugin that patches XML messages to remove elements that contain the literal string "SkipValue".
    """

    """Workaround: Skip elements that *say* they're skipped, but really just say "SkipValue" as a literal string."""

    # https://github.com/mvantellingen/python-zeep/issues/826#issuecomment-421286979
    def egress(self, envelope, http_headers, operation, binding_options):
        """
        Modifies the outgoing SOAP message to remove elements that contain the literal string "SkipValue".
        """
        request_message = etree.tostring(envelope).decode("utf-8")

        # SKIP THIS PATTERN:
        # any number of whitespace characters, optionally
        # and then SkipValue, surrounded by matching XML tags
        # the XML tags can have an auto-generated "nsx" namespace, where x is a single digit
        # and they can even define that namespace (which sometimes happens automatically) with xmlns=...
        not_skipped = re.compile(
            r'(?:\s+)?<(?:(?P<namespace>ns\d):)?(?P<tagname>\b\w+\b)(?: xmlns:(?P=namespace)="(?P<href>[^"]+)")?>SkipValue</(?:(?P=namespace):)?(?P=tagname)>'
        )

        # check whether envelope contains incorrect XML:
        if re.search(not_skipped, request_message):
            request_message = re.subn(not_skipped, "", request_message)[0]
            parser = etree.XMLParser()
            new_envelope = etree.XML(request_message, parser=parser)
            return new_envelope, http_headers
        # if no patching required, return unmodified envelope:
        else:
            return envelope, http_headers
