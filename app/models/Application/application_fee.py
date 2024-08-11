import pytz
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, DECIMAL, DateTime, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationFee(Base):
    __tablename__ = "application_fees"

    application_id = Column(Integer, ForeignKey('applications.id', name='fk_appfee_applications_id'), primary_key=True, nullable=False, index=True)
    fee_id = Column(Integer, ForeignKey('fees.id', name='fk_appfee_fees_id'), primary_key=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    fee = relationship("Fee", back_populates="application_fees")
    application = relationship("Application", back_populates="application_fees")
    
    # return relationships from other models