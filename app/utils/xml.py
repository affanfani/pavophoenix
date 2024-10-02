import decimal
from datetime import date
from typing import Any, Optional
from pydantic import BaseModel
from lxml import etree
from lxml.etree import QName
from zeep.xsd import SkipValue

def create_xml_element(tag: str, text: Optional[str] = None, attrib: dict = None, nsmap: dict = None) -> etree.Element:
    if ":" in tag:
        prefix, local = tag.split(":")
        namespace = nsmap.get(prefix) if nsmap else None
        if not namespace:
            raise ValueError(f"Prefix {prefix} not found in nsmap")
        element = etree.Element(QName(namespace, local), nsmap=nsmap)
    else:
        element = etree.Element(tag, nsmap=nsmap)
        
    if text:
        element.text = text
    if attrib:
        updated_attrib = {QName(nsmap.get(k.split(":")[0]) if ":" in k else None, k): v for k, v in attrib.items()}
        element.attrib.update(updated_attrib)
    return element

def model_to_xml(element: etree.Element, model: BaseModel, namespace_prefix: str = None) -> None:
    nsmap = element.nsmap if namespace_prefix else None
    for field_name, field_value in model:
        tag = f"{namespace_prefix}:{field_name}" if namespace_prefix else field_name
        if field_value is None:
            continue
        if isinstance(field_value, BaseModel):
            child_element = create_xml_element(tag, nsmap=nsmap)
            model_to_xml(child_element, field_value, namespace_prefix)
            element.append(child_element)
        elif isinstance(field_value, list):
            for item in field_value:
                child_element = create_xml_element(tag, nsmap=nsmap)
                model_to_xml(child_element, item, namespace_prefix)
                element.append(child_element)
        else:
            if isinstance(field_value, bool):
                field_value = str(field_value).lower()  # Convert boolean to lowercase string
            child_element = create_xml_element(tag, str(field_value), nsmap=nsmap)
            element.append(child_element)