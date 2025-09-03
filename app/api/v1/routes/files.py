from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import session_scope
from app.services.file_service import FileService
from app.services.s3_tracking_service import S3TrackingService
from app.schemas.file import (
    FilePathResponseDTO,
    FilePresignedUrlResponseDTO,
    FileRegisterRequestDTO,
    FileBatchRequestDTO,
    FileBatchResponseDTO
)
from app.core.middleware.oauth import OAuthMiddleware

oauth_middleware = OAuthMiddleware()

router = APIRouter()

@router.get("/path/{filename}", response_model=FilePathResponseDTO)
async def get_file_path(
    filename: str,
    file_type: Optional[str] = Query(None, description="Optional file type filter"),
    db: Session = Depends(session_scope),
    _: dict = Depends(oauth_middleware)
):
    """
    Get the S3 path for a file by its filename.
    
    Args:
        filename: The name of the file to retrieve
        file_type: Optional filter by file type (e.g., 'SIGNED_PFA', 'signature')
        
    Returns:
        FilePathResponseDTO containing the S3 path and metadata
    """
    file_service = FileService(db)
    result = await file_service.get_file_path(filename, file_type)
    
    if not result:
        raise HTTPException(status_code=404, detail=f"File {filename} not found")
    
    return result

@router.get("/url/{filename}", response_model=FilePresignedUrlResponseDTO)
async def get_presigned_url(
    filename: str,
    expiration: int = Query(3600, ge=60, le=86400, description="URL expiration in seconds"),
    file_type: Optional[str] = Query(None, description="Optional file type filter"),
    db: Session = Depends(session_scope),
    _: dict = Depends(oauth_middleware)
):
    """
    Get a presigned URL for a file by its filename.
    
    Args:
        filename: The name of the file to retrieve
        expiration: URL expiration time in seconds (default: 3600, max: 86400)
        file_type: Optional filter by file type
        
    Returns:
        FilePresignedUrlResponseDTO containing the presigned URL
    """
    file_service = FileService(db)
    result = await file_service.get_presigned_url(filename, expiration, file_type)
    
    if not result:
        raise HTTPException(status_code=404, detail=f"File {filename} not found")
    
    return result

@router.post("/register", response_model=FilePathResponseDTO)
async def register_file(
    request: FileRegisterRequestDTO,
    db: Session = Depends(session_scope),
    _: dict = Depends(oauth_middleware)
):
    """
    Register a new file path in the database.
    
    Args:
        request: File registration details including name, type, and S3 path
        
    Returns:
        FilePathResponseDTO confirming the registered file
    """
    file_service = FileService(db)
    result = await file_service.register_file(request)
    
    return result

@router.post("/paths/batch", response_model=FileBatchResponseDTO)
async def get_file_paths_batch(
    request: FileBatchRequestDTO,
    db: Session = Depends(session_scope),
    _: dict = Depends(oauth_middleware)
):
    """
    Get S3 paths for multiple files in a single request.
    
    Args:
        request: List of filenames to retrieve
        
    Returns:
        FileBatchResponseDTO containing paths for all requested files
    """
    file_service = FileService(db)
    result = await file_service.get_file_paths_batch(request.filenames)
    
    return result

# Simple S3 tracking endpoints - no complex validation

@router.post("/track")
async def track_s3_upload(
    request: dict,
    db: Session = Depends(session_scope)
):
    """
    Track an S3 file upload - simple insert with no validation.
    This endpoint is for internal use and doesn't require authentication.
    
    Args:
        request: Dict containing filename, s3_path, and optional meta_data
        
    Returns:
        Dict with success status and record ID
    """
    service = S3TrackingService(db)
    
    # Extract required fields
    filename = request.get("filename")
    s3_path = request.get("s3_path")
    
    if not filename or not s3_path:
        raise HTTPException(
            status_code=400,
            detail="filename and s3_path are required"
        )
    
    # Track the upload with all provided data
    result = service.track_upload(
        filename=filename,
        s3_path=s3_path,
        file_type=request.get("file_type"),
        application_id=request.get("application_id"),
        quote_id=request.get("quote_id"),
        entity_type=request.get("entity_type"),
        entity_id=request.get("entity_id"),
        uploaded_by=request.get("uploaded_by"),
        meta_data=request.get("meta_data")
    )
    
    if result["success"]:
        return result
    else:
        raise HTTPException(status_code=500, detail=result.get("error"))

@router.get("/find/{filename}")
async def find_s3_file(
    filename: str,
    db: Session = Depends(session_scope)
):
    """
    Find a file by filename - returns most recent upload.
    
    Args:
        filename: Name of the file to find
        
    Returns:
        File information including S3 path
    """
    service = S3TrackingService(db)
    result = service.find_file(filename)
    
    if result:
        return result
    
    raise HTTPException(status_code=404, detail=f"File {filename} not found")

@router.get("/find-by-application/{application_id}")
async def find_files_by_application(
    application_id: str,
    db: Session = Depends(session_scope)
):
    """
    Find all files for an application.
    
    Args:
        application_id: Application ID to search for
        
    Returns:
        List of files for the application
    """
    service = S3TrackingService(db)
    results = service.find_by_application(application_id)
    return {"files": results, "count": len(results)}

@router.get("/find-by-quote/{quote_id}")
async def find_files_by_quote(
    quote_id: str,
    db: Session = Depends(session_scope)
):
    """
    Find all files for a quote.
    
    Args:
        quote_id: Quote ID to search for
        
    Returns:
        List of files for the quote
    """
    service = S3TrackingService(db)
    results = service.find_by_quote(quote_id)
    return {"files": results, "count": len(results)}