from pydantic import BaseModel, Field, constr
from typing import Optional

class LinesOfBusinessRequest(BaseModel):
    applicationUID: Optional[str]