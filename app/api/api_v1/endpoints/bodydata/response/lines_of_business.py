from pydantic import BaseModel, Field
from typing import List, Optional
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class LineOfBusinessResponse(BaseModel):
    uid: str
    name: str

class LinesOfBusinessResponse(BaseModel):
    applicationUID: Optional[str]
    lobs: List[LineOfBusinessResponse]

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True
