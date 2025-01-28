import decimal
from .base import BaseDTO
from typing import Optional


class LobDTO(BaseDTO):
    lob_uid: str
    lob_name: str
    minimum_earned_percent: Optional[decimal.Decimal] = None

