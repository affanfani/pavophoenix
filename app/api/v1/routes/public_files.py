from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import session_scope


from types import SimpleNamespace
from app.services.application import ApplicationService
from app.utils.aws import generate_presigned_url

router = APIRouter()

@router.get("/applications/{application_uid}/files/{file_id}/presigned-url")
async def get_file_presigned_url(
    application_uid: str,
    file_id: int,
    db: Session = Depends(session_scope)
):
    """
    Generate a AWS S3 presigned URL for viewing a specific file.
    This endpoint should be called when the user clicks the view button in portal-web
    """
    if not application_uid or application_uid == "null":
        raise HTTPException(
            status_code=400,
            detail="Invalid application ID"
        )

    application_service = ApplicationService(db)
    
    # Get the file from database
    file = application_service.get_file_by_id(file_id)
    if not file:
        raise HTTPException(
            status_code=404,
            detail="File not found"
        )
        
    # Verify file belongs to the application
    if str(file.application.application_uid) != application_uid:
        raise HTTPException(
            status_code=403,
            detail=f"File does not belong to this application: {file.application.application_uid} != {application_uid}"
        )
    
    # Generate presigned URL
    presigned_url = await generate_presigned_url(file.url)
    if not presigned_url:
        raise HTTPException(
            status_code=404,
            detail=f"File not found in storage: {file.url}"
        )
    
    return {"url": presigned_url}


__all__ = ["router"]