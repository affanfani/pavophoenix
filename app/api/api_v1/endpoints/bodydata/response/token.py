from pydantic import BaseModel, Field
from typing import Optional
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class TokenResponse(BaseModel):
    access_token: str = Field(alias='accessToken')
    refresh_token: str = Field(alias='refreshToken')
    expires_in: int = Field(alias='expiresIn')
    scope: str = Field(alias='scope')
    token_type: str = Field(alias='tokenType')

    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True