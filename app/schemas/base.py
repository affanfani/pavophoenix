from pydantic import BaseModel

def to_camel(string: str) -> str:
    # Split the string into words, capitalize the first letter of each word
    # (except the first one), and join them back together
    return ''.join(word if i == 0 else word.capitalize() for i, word in enumerate(string.split('_')))

class BaseDTO(BaseModel):
    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True

    def dict(self, **kwargs):
        return super().dict(**kwargs, exclude_none=True)