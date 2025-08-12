import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, func, DECIMAL
from sqlalchemy.orm import relationship

from app.db.base import Base

class LineOfBusiness(Base):
    __tablename__ = "lines_of_business"

    line_of_business_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(50), nullable=False)
    minimum_earned_percent = Column(DECIMAL(10,2), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    policies = relationship("Policy", back_populates="line_of_business")
    endorsements = relationship("Endorsement", back_populates="line_of_business")

    # return relationships from other models
    provider_lines_of_business = relationship("ProviderLineOfBusiness", back_populates="line_of_business")