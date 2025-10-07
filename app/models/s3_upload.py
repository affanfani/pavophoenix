"""
S3 Upload Model

Simple model for tracking S3 file uploads without complex constraints.
"""

from sqlalchemy import Column, Integer, String, DateTime, JSON, func
from app.db.base import Base
from datetime import datetime

class S3Upload(Base):
    """Model for tracking S3 file uploads"""
    
    __tablename__ = "s3_uploads"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    s3_path = Column(String(500), nullable=False)
    file_type = Column(String(50))
    application_id = Column(String(50))
    quote_id = Column(String(50))
    entity_type = Column(String(50))
    entity_id = Column(String(50))
    uploaded_at = Column(DateTime, default=func.now())
    uploaded_by = Column(String(255))
    meta_data = Column(JSON)
    
    def to_dict(self):
        """Convert model to dictionary"""
        return {
            "id": self.id,
            "filename": self.filename,
            "s3_path": self.s3_path,
            "file_type": self.file_type,
            "application_id": self.application_id,
            "quote_id": self.quote_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "uploaded_at": self.uploaded_at.isoformat() if self.uploaded_at else None,
            "uploaded_by": self.uploaded_by,
            "meta_data": self.meta_data
        }