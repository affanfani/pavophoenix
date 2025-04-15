import pytz
from datetime import datetime

from sqlalchemy import DECIMAL, Column, Integer, String, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationAmountDue(Base):
    __tablename__ = "application_amount_dues"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_apppay_applications_id'), nullable=False)
    amount_due = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="application_amount_dues")
    
    # return relationships from other models