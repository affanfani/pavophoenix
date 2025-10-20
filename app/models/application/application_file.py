from sqlalchemy import Column, ForeignKey, String, DateTime, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationFile(Base):
    __tablename__ = "application_files"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_appfile_applications_id'), nullable=False)
    name = Column(String(200), nullable=False)
    type = Column(String(35), nullable=False)
    url = Column(String(2000), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="application_files")

    # return relationships from other models
