from datetime import datetime
from pydantic import BaseModel, ConfigDict
from typing import Any
from lxml import etree

from app.utils.xml import create_xml_element, model_to_xml

def to_camel(string: str) -> str:
    # Split the string into words, capitalize the first letter of each word
    # (except the first one), and join them back together
    return ''.join(word if i == 0 else word.capitalize() for i, word in enumerate(string.split('_')))

class BaseDTO(BaseModel):
    class Config:
        alias_generator = to_camel
        populate_by_name = True
        use_enum_values = True
        anystr_strip_whitespace = True
        allow_population_by_field_name = True
        allow_population_by_alias = True
        json_encoders = {
            datetime: lambda v: v.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        }
    
    def dict(self, **kwargs: Any) -> dict:
        # Extend the dict method to always exclude None values
        return super().model_dump(**kwargs, exclude_none=True, by_alias=True)

    def json(self, **kwargs: Any) -> str:
        # Extend the json method to use the customized dict method
        return super().model_dump_json(**kwargs, exclude_none=True, by_alias=True)
    
class XMLBase(BaseDTO):
    def to_xml(self) -> str:
        # Create the root element of the XML document
        root = create_xml_element(self.__class__.__name__)
        # Convert the model to XML
        model_to_xml(root, self)
        # Return the XML string
        return etree.tostring(root, encoding='unicode', xml_declaration=True)