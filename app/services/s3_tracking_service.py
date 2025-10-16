"""
S3 Tracking Service

Simple service for tracking S3 uploads without complex validation or constraints.
"""

import logging
from typing import Optional, Dict, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.models.s3_upload import S3Upload

logger = logging.getLogger(__name__)

class S3TrackingService:
    """Service for tracking S3 file uploads"""
    
    def __init__(self, db: Session):
        """Initialize the service with a database session"""
        self.db = db
    
    def track_upload(
        self,
        filename: str,
        s3_path: str,
        file_type: Optional[str] = None,
        application_id: Optional[str] = None,
        quote_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        uploaded_by: Optional[str] = None,
        meta_data: Optional[Dict] = None
    ) -> Dict:
        """
        Track an S3 upload - simple insert with no validation.
        
        Args:
            filename: Name of the file
            s3_path: Full S3 path where file is stored
            file_type: Optional type of file
            application_id: Optional application ID
            quote_id: Optional quote ID
            entity_type: Optional entity type
            entity_id: Optional entity ID
            uploaded_by: Optional user who uploaded
            meta_data: Optional additional metadata
            
        Returns:
            Dict with success status and record ID or error
        """
        try:
            upload = S3Upload(
                filename=filename,
                s3_path=s3_path,
                file_type=file_type,
                application_id=application_id,
                quote_id=quote_id,
                entity_type=entity_type,
                entity_id=entity_id,
                uploaded_by=uploaded_by,
                meta_data=meta_data
            )
            
            self.db.add(upload)
            self.db.commit()
            self.db.refresh(upload)
            
            logger.info(f"Tracked S3 upload: {filename} at {s3_path} with ID {upload.id}")
            
            return {
                "success": True,
                "id": upload.id,
                "message": "File tracked successfully"
            }
            
        except Exception as e:
            logger.error(f"Failed to track upload for {filename}: {str(e)}")
            self.db.rollback()
            
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to track file"
            }
    
    def find_file(self, filename: str) -> Optional[Dict]:
        """
        Find the most recent upload of a file by filename.
        
        Args:
            filename: Name of the file to find
            
        Returns:
            Dict with file information or None if not found
        """
        try:
            upload = self.db.query(S3Upload).filter(
                S3Upload.filename == filename
            ).order_by(desc(S3Upload.uploaded_at)).first()
            
            if upload:
                return upload.to_dict()
            
            logger.debug(f"File not found: {filename}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to find file {filename}: {str(e)}")
            return None
    
    def find_by_s3_path(self, s3_path: str) -> Optional[Dict]:
        """
        Find a file by its S3 path.
        
        Args:
            s3_path: S3 path of the file
            
        Returns:
            Dict with file information or None if not found
        """
        try:
            upload = self.db.query(S3Upload).filter(
                S3Upload.s3_path == s3_path
            ).first()
            
            if upload:
                return upload.to_dict()
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to find file by path {s3_path}: {str(e)}")
            return None
    
    def find_by_application(self, application_id: str) -> List[Dict]:
        """
        Find all files for an application.
        
        Args:
            application_id: Application ID to search for
            
        Returns:
            List of file dictionaries
        """
        try:
            uploads = self.db.query(S3Upload).filter(
                S3Upload.application_id == application_id
            ).order_by(desc(S3Upload.uploaded_at)).all()
            
            return [upload.to_dict() for upload in uploads]
            
        except Exception as e:
            logger.error(f"Failed to find files for application {application_id}: {str(e)}")
            return []
    
    def find_by_quote(self, quote_id: str) -> List[Dict]:
        """
        Find all files for a quote.
        
        Args:
            quote_id: Quote ID to search for
            
        Returns:
            List of file dictionaries
        """
        try:
            uploads = self.db.query(S3Upload).filter(
                S3Upload.quote_id == quote_id
            ).order_by(desc(S3Upload.uploaded_at)).all()
            
            return [upload.to_dict() for upload in uploads]
            
        except Exception as e:
            logger.error(f"Failed to find files for quote {quote_id}: {str(e)}")
            return []