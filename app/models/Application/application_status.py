import pytz
from datetime import datetime

from sqlalchemy import Column, Integer, String, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationStatus(Base):
    __tablename__ = "application_statuses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_uid = Column(String(35), ForeignKey('applications.application_uid', name='fk_appstat_applications_application_uid'), nullable=False)
    status = Column(String(50), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="application_statuses")
    
    # return relationships from other models