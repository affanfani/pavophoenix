from pydantic import BaseModel, Field, constr
from typing import Optional

class ApplicationRequest(BaseModel):
    applicationUID: Optional[str]
    dataOnly: Optional[bool]