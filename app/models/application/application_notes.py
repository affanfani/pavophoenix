from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class ApplicationNote(Base):
    __tablename__ = "applications_notes"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    application_id = Column(Integer, ForeignKey('applications.id'), nullable=False, index=True)
    description = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    created_by = Column(String(128), nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(String(128), nullable=True)

    # Relationship to Application model (optional but useful)
    application = relationship("Application", back_populates="notes")
