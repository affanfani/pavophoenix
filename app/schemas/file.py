from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from datetime import datetime

class FileMetadata(BaseModel):
    """Additional metadata for a file."""
    application_uid: Optional[str] = None
    created_at: Optional[str] = None
    file_id: Optional[int] = None

class FilePathResponseDTO(BaseModel):
    """Response containing the S3 path for a file."""
    filename: str = Field(..., description="The name of the file")
    s3_path: str = Field(..., description="The S3 path/key for the file")
    file_type: str = Field(..., description="The type of file (e.g., SIGNED_PFA, signature)")
    bucket: str = Field(..., description="The S3 bucket name")
    metadata: Optional[FileMetadata] = Field(None, description="Additional file metadata")
    
    class Config:
        json_schema_extra = {
            "example": {
                "filename": "FinanceAgreement_qt_3263eVB8rZwJnUVD0JuUZCCDonL_signed.pdf",
                "s3_path": "2025/09/SIGNED_PFA/qt_3263eVB8rZwJnUVD0JuUZCCDonL/FinanceAgreement_qt_3263eVB8rZwJnUVD0JuUZCCDonL_signed.pdf",
                "file_type": "SIGNED_PFA",
                "bucket": "dev-pavo-portal-uploads",
                "metadata": {
                    "application_uid": "app_3263eVB8rZwJnUVD0JuUZCCDonL",
                    "created_at": "2025-09-01T12:00:00Z",
                    "file_id": 123
                }
            }
        }

class FilePresignedUrlResponseDTO(BaseModel):
    """Response containing a presigned URL for a file."""
    filename: str = Field(..., description="The name of the file")
    url: str = Field(..., description="The presigned URL for accessing the file")
    expires_in: int = Field(..., description="URL expiration time in seconds")
    s3_path: str = Field(..., description="The S3 path/key for the file")
    metadata: Optional[FileMetadata] = Field(None, description="Additional file metadata")
    
    class Config:
        json_schema_extra = {
            "example": {
                "filename": "signature_3263zFsQnz8Dk4ozVrVX4OatBgZ.png",
                "url": "https://dev-pavo-portal-uploads.s3.amazonaws.com/2025/09/signatures/...",
                "expires_in": 3600,
                "s3_path": "2025/09/signatures/signature_3263zFsQnz8Dk4ozVrVX4OatBgZ.png",
                "metadata": {
                    "application_uid": "app_3263eVB8rZwJnUVD0JuUZCCDonL",
                    "created_at": "2025-09-01T12:00:00Z",
                    "file_id": 124
                }
            }
        }

class FileRegisterRequestDTO(BaseModel):
    """Request to register a new file path."""
    filename: str = Field(..., description="The name of the file")
    s3_path: str = Field(..., description="The S3 path/key where the file is stored")
    file_type: str = Field(..., description="The type of file")
    application_uid: Optional[str] = Field(None, description="Associated application UID")
    
    class Config:
        json_schema_extra = {
            "example": {
                "filename": "document_xyz.pdf",
                "s3_path": "2025/09/documents/app_123/document_xyz.pdf",
                "file_type": "document",
                "application_uid": "app_3263eVB8rZwJnUVD0JuUZCCDonL"
            }
        }

class FileBatchRequestDTO(BaseModel):
    """Request for batch file path retrieval."""
    filenames: List[str] = Field(..., description="List of filenames to retrieve", min_items=1, max_items=100)
    
    class Config:
        json_schema_extra = {
            "example": {
                "filenames": [
                    "FinanceAgreement_qt_123_signed.pdf",
                    "signature_456.png",
                    "document_789.pdf"
                ]
            }
        }

class FileBatchResponseDTO(BaseModel):
    """Response for batch file path retrieval."""
    files: Dict[str, Optional[FilePathResponseDTO]] = Field(..., description="Map of filename to file path data")
    found_count: int = Field(..., description="Number of files found")
    missing_count: int = Field(..., description="Number of files not found")
    
    class Config:
        json_schema_extra = {
            "example": {
                "files": {
                    "file1.pdf": {
                        "filename": "file1.pdf",
                        "s3_path": "2025/09/documents/file1.pdf",
                        "file_type": "document",
                        "bucket": "dev-pavo-portal-uploads",
                        "metadata": None
                    },
                    "file2.png": None
                },
                "found_count": 1,
                "missing_count": 1
            }
        }

class FileErrorResponseDTO(BaseModel):
    """Error response for file operations."""
    error: str = Field(..., description="Error message")
    filename: str = Field(..., description="The filename that caused the error")
    detail: Optional[str] = Field(None, description="Additional error details")