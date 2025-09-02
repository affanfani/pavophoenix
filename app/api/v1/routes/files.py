from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import session_scope
from app.services.file_service import FileService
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