from .base import BaseDTO
from typing import Optional


class AdminUpdateApplicationFileRequestDTO(BaseDTO):
    name: Optional[str]
    type: Optional[str]
    url: Optional[str]