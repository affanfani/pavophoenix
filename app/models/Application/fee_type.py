import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class FeeType(Base):
    __tablename__ = "fee_types"

    id = Column(Integer, primary_key=True, nullable=False)
    name = Column(String(50), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # return relationships from other models
    application_fees = relationship("ApplicationFee", back_populates="fee_type")
    policy_fees = relationship("PolicyFee", back_populates="fee_type")