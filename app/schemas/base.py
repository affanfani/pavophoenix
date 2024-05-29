from pydantic import BaseModel, ConfigDict
from typing import Any

def to_camel(string: str) -> str:
    # Split the string into words, capitalize the first letter of each word
    # (except the first one), and join them back together
    return ''.join(word if i == 0 else word.capitalize() for i, word in enumerate(string.split('_')))

class BaseDTO(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        exclude_none=True
    )

    def dict(self, **kwargs: Any) -> dict:
        # Extend the dict method to always exclude None values
        return super().model_dump(**kwargs, exclude_none=True)

    def json(self, **kwargs: Any) -> str:
        # Extend the json method to use the customized dict method
        return super().model_dump_json(**kwargs, exclude_none=True)