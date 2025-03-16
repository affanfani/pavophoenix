from fastapi import APIRouter, HTTPException, Depends
from app.schemas.form_extraction import ExtractFormRequest, ExtractFormResponse
from app.schemas.form_extraction_results import GetExtractionResultsRequest, GetExtractionResultsResponse
from app.services.bedrock_automation import bedrock_automation
from app.core.middleware.oauth import require_scopes

router = APIRouter()

@router.post("/extract-form", response_model=ExtractFormResponse, status_code=202)
async def extract_form(request: ExtractFormRequest, _=Depends(require_scopes(["post:form_extraction", "*:api"]))):
    """
    Extract form data from a PDF document in S3 bucket.
    
    Args:
        request (ExtractFormRequest): The extraction request containing:
            - bucket_name: S3 bucket containing the input file
            - object_key: S3 key of the input file
            - output_bucket: (Optional) S3 bucket for output (defaults to input bucket)
            - output_prefix: (Optional) Prefix for output files (defaults to "output")
            
    Returns:
        ExtractFormResponse: Response containing job details and output location
    """
    try:
        return await bedrock_automation.extract_form(request)
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error extracting form: {str(e)}")

@router.post("/get-results", response_model=GetExtractionResultsResponse)
async def get_extraction_results(request: GetExtractionResultsRequest, _=Depends(require_scopes(["post:form_extraction", "*:api"]))):
    """
    Retrieve and parse the custom results from a completed form extraction Bedrock data automation job.
    
    Args:
        request (GetExtractionResultsRequest): The results request containing:
            - output_uri: S3 URI where results are stored (from the extract-form response)
            - invocation_id: Optional invocation ID to help locate the result file
            
    Returns:
        GetExtractionResultsResponse: The parsed JSON content from the result.json file
    """
    try:
        return await bedrock_automation.get_extraction_results(request.output_uri, request.invocation_id)
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving extraction results: {str(e)}")
