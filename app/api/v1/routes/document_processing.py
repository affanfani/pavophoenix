from fastapi import APIRouter, HTTPException, Depends
from app.services.bedrock_automation import bedrock_automation
from app.schemas.document_processing import DocumentProcessingRequest
from app.core.middleware.oauth import require_scopes
from typing import Dict, Any

router = APIRouter()

@router.post("/extract-form")
async def extract_form_fields(
    request: DocumentProcessingRequest,
    _=Depends(require_scopes(["post:document_processing", "*:api"]))
) -> Dict[str, Any]:
    try:
        # Use AWS Bedrock Data Automation instead
        response = await bedrock_automation.extract_form(request)
        return response

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing document: {str(e)}"
        ) 
