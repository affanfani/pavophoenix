import pytz
from datetime import datetime

from sqlalchemy import Column, Integer, String, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Endorsement(Base):
    __tablename__ = "endorsements"

    endorsement_uid = Column(String(35), primary_key=True, nullable=False)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_end_applications_id'), nullable=False, index=True)
    is_cancellation = Column(Boolean, default=False)
    custom_guid = Column(String(64), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    line_of_business_uid = Column(String(35), ForeignKey('lines_of_business.line_of_business_uid'), nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="endorsements")
    quotes = relationship("Quote", back_populates="endorsement")
    line_of_business = relationship("LineOfBusiness", back_populates="endorsements")

    # Return relationships from other models
    endorsement_policies = relationship("EndorsementPolicy", back_populates="endorsement")
