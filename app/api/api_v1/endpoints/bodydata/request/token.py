from pydantic import BaseModel, Field, constr

class TokenRequest(BaseModel):
    client_id: str = Field(alias='clientID')
    client_secret: str = Field(alias='clientSecret')
    grant_type: str = Field(alias='grantType') # 'access_token'
    scope: constr(strict=True, min_length=1) = Field(alias='scope')