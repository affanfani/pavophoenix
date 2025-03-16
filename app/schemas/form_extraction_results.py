from pydantic import BaseModel
from typing import Optional, Dict, Any

class GetExtractionResultsRequest(BaseModel):
    """
    Request model for retrieving form extraction results
    """
    output_uri: str
    invocation_id: Optional[str] = None

class GetExtractionResultsResponse(BaseModel):
    """
    Response model for form extraction results
    Contains only the inference results from Bedrock form extraction
    """
    status: str
    message: str
    inference_result: Dict[str, Any]
    source: Dict[str, str]
