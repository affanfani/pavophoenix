import pytest
from app.utils.io import PavoBase, FixJSON, PatchXml
from pydantic import BaseModel
from decimal import Decimal
from datetime import datetime
from zeep import Client
from lxml import etree


# Test models for PavoBase
class SampleModel(PavoBase):
    a: str
    b: int
    c: float


@pytest.fixture
def plugin():
    return PatchXml()


# Test PavoBase.dict() method
def test_pavo_base_dict():
    test_data = SampleModel(a="hello", b=5, c=3.5)
    expected_output = {"a": "hello", "b": 5, "c": 3.5}

    # Test if the output of dict method matches the expected_output
    assert test_data.dict() == expected_output


# Test FixJSON.default() method
def test_fix_json_default():
    fix_json = FixJSON()

    # Test Decimal conversion to float
    decimal_value = Decimal("5.5")
    float_value = 5.5
    assert fix_json.default(decimal_value) == float_value

    # Test datetime conversion to string
    dt = datetime(2023, 4, 11)
    dt_str = "2023-04-11 00:00:00"
    assert fix_json.default(dt) == dt_str


# Test PatchXml.egress() method
def test_patch_xml_egress():
    patch_xml = PatchXml()

    # Test XML string with a "SkipValue" element that should be removed
    test_xml = """
    <root>
        <ns1:tagname xmlns:ns1="http://www.example.com">SkipValue</ns1:tagname>
        <tagname>SkipValue</tagname>
    </root>
    """

    # Expected output after removing "SkipValue" elements
    expected_output = """
    <root>
    </root>
    """

    # Create an XML envelope from the test_xml string
    envelope = etree.fromstring(test_xml)

    # Apply the egress method to the envelope
    patched_envelope, _ = patch_xml.egress(envelope, None, None, None)

    # Convert the patched_envelope back to a string for comparison
    patched_xml = etree.tostring(patched_envelope).decode("utf-8")

    # Compare the output with the expected_output
    assert patched_xml.strip() == expected_output.strip()


def test_skip_value_removed(plugin):
    # Ensure that elements with "SkipValue" literal string are removed
    xml = """<root><foo>SkipValue</foo></root>"""
    envelope = etree.fromstring(xml)
    new_envelope, http_headers = plugin.egress(envelope, {}, None, {})
    assert "SkipValue" not in etree.tostring(new_envelope).decode("utf-8")


def test_namespace_skipped(plugin):
    # Ensure that elements with a namespace are correctly patched
    xml = (
        """<root><ns1:foo xmlns:ns1="http://example.com/">SkipValue</ns1:foo></root>"""
    )
    envelope = etree.fromstring(xml)
    new_envelope, http_headers = plugin.egress(envelope, {}, None, {})
    assert "SkipValue" not in etree.tostring(new_envelope).decode("utf-8")
    assert b'xmlns:ns1="http://example.com/"' in etree.tostring(new_envelope)


def test_multiple_skips(plugin):
    # Ensure that multiple elements with "SkipValue" are removed
    xml = """<root><foo>SkipValue</foo><bar>SkipValue</bar></root>"""
    envelope = etree.fromstring(xml)
    new_envelope, http_headers = plugin.egress(envelope, {}, None, {})
    assert "SkipValue" not in etree.tostring(new_envelope).decode("utf-8")
    assert b"<foo></foo>" not in etree.tostring(new_envelope)
    assert b"<bar></bar>" not in etree.tostring(new_envelope)


def test_no_skip(plugin):
    # Ensure that elements without "SkipValue" are not removed
    xml = """<root><foo>hello</foo></root>"""
    envelope = etree.fromstring(xml)
    new_envelope, http_headers = plugin.egress(envelope, {}, None, {})
    assert b"<foo>hello</foo>" in etree.tostring(new_envelope)


def test_no_patch_required(plugin):
    # Ensure that if no patching is required, the original envelope is returned
    xml = """<root><foo>hello</foo></root>"""
    envelope = etree.fromstring(xml)
    new_envelope, http_headers = plugin.egress(envelope, {}, None, {})
    assert etree.tostring(envelope) == etree.tostring(new_envelope)
