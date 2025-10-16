import os
from typing import Optional, List, Dict
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from functools import lru_cache
import logging

from app.models.application.application_file import ApplicationFile
from app.models.application.application import Application
from app.utils import aws as aws_utils
from app.schemas.file import (
    FilePathResponseDTO,
    FilePresignedUrlResponseDTO,
    FileRegisterRequestDTO,
    FileMetadata
)

logger = logging.getLogger(__name__)

class FileService:
    """Service for managing file paths and URLs."""
    
    def __init__(self, db: Session):
        self.db = db
        self.bucket_name = os.getenv("AWS_ACCESS_S3_BUCKET", "dev-pavo-portal-uploads")
    
    async def get_file_path(
        self, 
        filename: str, 
        file_type: Optional[str] = None
    ) -> Optional[FilePathResponseDTO]:
        """
        Retrieve the S3 path for a file from the database.
        
        Args:
            filename: The name of the file
            file_type: Optional file type filter
            
        Returns:
            FilePathResponseDTO with S3 path and metadata, or None if not found
        """
        try:
            # Build query
            query = self.db.query(ApplicationFile).filter(
                ApplicationFile.name == filename,
                ApplicationFile.deleted_at.is_(None)
            )
            
            # Add type filter if provided
            if file_type:
                query = query.filter(ApplicationFile.type == file_type)
            
            # Get the most recent file
            app_file = query.order_by(ApplicationFile.created_at.desc()).first()
            
            if not app_file:
                logger.warning(f"File not found in database: {filename}")
                return None
            
            # Get application details if available
            application = None
            if app_file.application_id:
                application = self.db.query(Application).filter(
                    Application.id == app_file.application_id
                ).first()
            
            return FilePathResponseDTO(
                filename=app_file.name,
                s3_path=app_file.url,
                file_type=app_file.type,
                bucket=self.bucket_name,
                metadata=FileMetadata(
                    application_uid=application.application_uid if application else None,
                    created_at=app_file.created_at.isoformat() if app_file.created_at else None,
                    file_id=app_file.id
                )
            )
            
        except Exception as e:
            logger.error(f"Error retrieving file path: {str(e)}")
            return None
    
    async def get_presigned_url(
        self,
        filename: str,
        expiration: int = 3600,
        file_type: Optional[str] = None
    ) -> Optional[FilePresignedUrlResponseDTO]:
        """
        Generate a presigned URL for a file.
        
        Args:
            filename: The name of the file
            expiration: URL expiration time in seconds
            file_type: Optional file type filter
            
        Returns:
            FilePresignedUrlResponseDTO with presigned URL, or None if not found
        """
        # First get the file path
        file_path_dto = await self.get_file_path(filename, file_type)
        
        if not file_path_dto:
            return None
        
        try:
            # Generate presigned URL using the AWS utils
            # The Phoenix AWS utils expects just the object_name and expiration
            presigned_url = await aws_utils.generate_presigned_url(
                object_name=file_path_dto.s3_path,
                expiration=expiration
            )
            
            if not presigned_url:
                logger.error(f"Failed to generate presigned URL for {filename}")
                return None
            
            return FilePresignedUrlResponseDTO(
                filename=filename,
                url=presigned_url,
                expires_in=expiration,
                s3_path=file_path_dto.s3_path,
                metadata=file_path_dto.metadata
            )
            
        except Exception as e:
            logger.error(f"Error generating presigned URL: {str(e)}")
            return None
    
    async def register_file(
        self,
        request: FileRegisterRequestDTO
    ) -> FilePathResponseDTO:
        """
        Register a new file path in the database.
        
        Args:
            request: File registration details
            
        Returns:
            FilePathResponseDTO confirming the registered file
        """
        try:
            # Check if file already exists
            existing = self.db.query(ApplicationFile).filter(
                ApplicationFile.name == request.filename,
                ApplicationFile.url == request.s3_path,
                ApplicationFile.deleted_at.is_(None)
            ).first()
            
            if existing:
                logger.info(f"File already registered: {request.filename}")
                return FilePathResponseDTO(
                    filename=existing.name,
                    s3_path=existing.url,
                    file_type=existing.type,
                    bucket=self.bucket_name,
                    metadata=FileMetadata(
                        application_uid=request.application_uid,
                        created_at=existing.created_at.isoformat() if existing.created_at else None,
                        file_id=existing.id
                    )
                )
            
            # Get application if UID provided
            application = None
            if request.application_uid:
                application = self.db.query(Application).filter(
                    Application.uid == request.application_uid
                ).first()
            
            # Create new file record
            new_file = ApplicationFile(
                application_id=application.id if application else None,
                name=request.filename,
                type=request.file_type,
                url=request.s3_path,
                created_at=datetime.now(timezone.utc)
            )
            
            self.db.add(new_file)
            self.db.commit()
            
            logger.info(f"Registered new file: {request.filename} at {request.s3_path}")
            
            return FilePathResponseDTO(
                filename=new_file.name,
                s3_path=new_file.url,
                file_type=new_file.type,
                bucket=self.bucket_name,
                metadata=FileMetadata(
                    application_uid=request.application_uid,
                    created_at=new_file.created_at.isoformat() if new_file.created_at else None,
                    file_id=new_file.id
                )
            )
            
        except Exception as e:
            logger.error(f"Error registering file: {str(e)}")
            self.db.rollback()
            raise
    
    async def get_file_paths_batch(
        self,
        filenames: List[str]
    ) -> Dict[str, Optional[FilePathResponseDTO]]:
        """
        Get S3 paths for multiple files in a single query.
        
        Args:
            filenames: List of filenames to retrieve
            
        Returns:
            Dictionary mapping filenames to their FilePathResponseDTO (or None if not found)
        """
        try:
            # Query all files at once
            files = self.db.query(ApplicationFile).filter(
                ApplicationFile.name.in_(filenames),
                ApplicationFile.deleted_at.is_(None)
            ).all()
            
            # Build response dictionary
            result = {}
            files_dict = {f.name: f for f in files}
            
            # Get application UIDs if needed
            app_ids = [f.application_id for f in files if f.application_id]
            applications = {}
            if app_ids:
                apps = self.db.query(Application).filter(
                    Application.id.in_(app_ids)
                ).all()
                applications = {a.id: a for a in apps}
            
            for filename in filenames:
                if filename in files_dict:
                    app_file = files_dict[filename]
                    application = applications.get(app_file.application_id)
                    
                    result[filename] = FilePathResponseDTO(
                        filename=app_file.name,
                        s3_path=app_file.url,
                        file_type=app_file.type,
                        bucket=self.bucket_name,
                        metadata=FileMetadata(
                            application_uid=application.application_uid if application else None,
                            created_at=app_file.created_at.isoformat() if app_file.created_at else None,
                            file_id=app_file.id
                        )
                    )
                else:
                    result[filename] = None
            
            return result
            
        except Exception as e:
            logger.error(f"Error in batch file retrieval: {str(e)}")
            return {filename: None for filename in filenames}
    
    @lru_cache(maxsize=1000)
    def _get_cached_path(self, filename: str) -> Optional[str]:
        """
        Simple in-memory cache for frequently accessed files.
        Cache is cleared when service is reinitialized.
        
        Args:
            filename: The filename to lookup
            
        Returns:
            Cached S3 path or None
        """
        # This is a placeholder for actual cache implementation
        # In production, consider using Redis or similar
        return None