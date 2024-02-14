from pydantic import BaseModel, Field
import re

def to_camel(string: str) -> str:
    return ''.join(word.capitalize() if i else word for i, word in enumerate(string.split('_')))

class HeartbeatResponse(BaseModel):
    status: str = Field(alias='status')
    db_connectivity: str = Field(alias='dbConnectivity')
    query_success: str = Field(alias='querySuccess')
    
    class Config:
        alias_generator = to_camel
        allow_population_by_field_name = True