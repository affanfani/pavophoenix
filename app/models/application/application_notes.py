from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func,Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base

class ApplicationNote(Base):
    __tablename__ = "application_notes"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    application_id = Column(Integer, ForeignKey('applications.id'), nullable=False, index=True)
    description = Column(String(1024), nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    created_by = Column(Integer, nullable=True)
    is_admin = Column(Boolean, nullable=True, server_default="0")
    deleted_at = Column(DateTime, nullable=True)
    deleted_by = Column(Integer, nullable=True)

    # Relationship to Application model (optional but useful)
    application = relationship("Application", back_populates="notes")
