from datetime import datetime

from sqlalchemy import Column, String, DECIMAL, DateTime

from app.db.base import Base

class PolicyFee(Base):
    __tablename__ = "policy_fees"

    policy_uid = Column(String(35), primary_key=True, nullable=False)
    fee_type_uid = Column(String(35), primary_key=True, nullable=False)
    amount = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)