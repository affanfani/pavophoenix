from datetime import datetime

from sqlalchemy import Column, String, Integer, Enum, DateTime, Boolean

from app.db.base import Base

class PolicyIntermediary(Base):
    __tablename__ = "policy_intermediaries"

    policy_uid = Column(String(35), primary_key=True, nullable=False, index=True)
    intermediary_uid = Column(String(35), primary_key=True, nullable=False, index=True)
    placement = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)