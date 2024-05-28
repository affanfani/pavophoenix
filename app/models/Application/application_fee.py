import pytz
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, DECIMAL, DateTime, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationFee(Base):
    __tablename__ = "application_fees"

    application_uid = Column(String(35), ForeignKey('applications.application_uid', name='fk_appfee_applications_application_uid'), primary_key=True, nullable=False, index=True)
    fee_type_id = Column(Integer, ForeignKey('fee_types.id', name="fk_appfee_fee_types_id"), primary_key=True, nullable=False)
    amount = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    fee_type = relationship("FeeType", back_populates="application_fees")
    application = relationship("Application", back_populates="application_fees")
    
    # return relationships from other models