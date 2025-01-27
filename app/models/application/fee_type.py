import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

FEE_TYPE_MAP = {
    1: "policy_fee", 
    2: "broker_fee", 
    3: "tax_stamp_fee",
    4: "late_fee",
    5: "cancel_fee"
}

class FeeType(Base):
    __tablename__ = "fee_types"

    id = Column(Integer, primary_key=True, nullable=False)
    name = Column(String(50), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # return relationships from other models
    fees = relationship("Fee", back_populates="fee_type")