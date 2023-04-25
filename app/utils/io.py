import re
from typing import Any
from zeep import Plugin
from lxml import etree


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


def get_class(cls: str, parent_levels: int = 0) -> Any:
    """
    Get a class programmatically from its string representation.
    See https://stackoverflow.com/a/452981.
    """
    parts = cls.split(".")
    module = "." * parent_levels + ".".join(parts[:-1])
    m = __import__(module)
    for comp in parts[1:]:
        m = getattr(m, comp)
    return m
