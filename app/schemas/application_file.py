from .base import BaseDTO
from typing import Optional


class AdminUpdateApplicationFileRequestDTO(BaseDTO):
    name: Optional[str]
    file_type: Optional[str]
    url: Optional[str]    