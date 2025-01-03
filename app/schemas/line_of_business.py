import decimal
from .base import BaseDTO
from typing import Optional


class LobDTO(BaseDTO):
    uid: str
    name: str
    minimum_earned_percent: Optional[decimal.Decimal] = None

