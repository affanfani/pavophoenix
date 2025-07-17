from typing import List, Optional

from ..base import XMLBase

from app.schemas.provider.pbs import (
    DataDTO,
    RequestOptionsDTO,
)

class AuthenticationDTO(XMLBase):
    UserName: str
    Password: str
    PortfolioCode: str
    UserType: str

class QuoteInfoDTO(XMLBase):
    QuoteNumber: int
    ReturnPFA: bool

class FirstLinkRequestDTO(XMLBase):
    Authentication: AuthenticationDTO
    Data: DataDTO

class QuoteIDDTO(XMLBase):
    Authentication: AuthenticationDTO
    Data: QuoteInfoDTO
