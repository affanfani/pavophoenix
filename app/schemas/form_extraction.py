from pydantic import BaseModel
from typing import Optional, Dict

class ExtractFormRequest(BaseModel):
    bucket_name: str
    object_key: str
    output_bucket: Optional[str] = None
    output_prefix: Optional[str] = "output"

class ExtractFormResponse(BaseModel):
    status: str
    message: str
    job_details: Dict 