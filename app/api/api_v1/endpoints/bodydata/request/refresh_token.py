from pydantic import BaseModel, Field

class RefreshTokenRequest(BaseModel):
    client_id: str = Field(alias='clientID')
    refresh_token: str = Field(alias='refreshToken')