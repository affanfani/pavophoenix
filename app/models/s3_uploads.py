from sqlalchemy import Column, Integer, String, DateTime, JSON, func

from app.db.base import Base

class S3Uploads(Base):
    __tablename__ = "s3_uploads"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    filename = Column(String(255), nullable=False)
    s3_path = Column(String(500), nullable=False)
    file_type = Column(String(50), nullable=True)
    application_id = Column(String(50), nullable=True)
    quote_id = Column(String(50), nullable=True)
    entity_type = Column(String(50), nullable=True)
    entity_id = Column(String(50), nullable=True)
    uploaded_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    uploaded_by = Column(String(255), nullable=True)
    meta_data = Column(JSON, nullable=True)
    
    