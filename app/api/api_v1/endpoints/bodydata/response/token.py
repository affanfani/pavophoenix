from pydantic import BaseModel, Field
from typing import Optional
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    expires_in: int
    scope: str
    token_type: str

    class Config:
        #alias_generator = to_camel
        allow_population_by_field_name = True