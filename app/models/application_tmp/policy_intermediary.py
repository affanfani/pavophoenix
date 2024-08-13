import pytz
from datetime import datetime

from sqlalchemy import Column, String, Integer, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class PolicyIntermediary(Base):
    __tablename__ = "policy_intermediaries"

    policy_uid = Column(String(35), ForeignKey('policies.policy_uid', name='fk_polint_policies_policy_uid'), primary_key=True, nullable=False, index=True)
    intermediary_uid = Column(String(35), ForeignKey('intermediaries.intermediary_uid', name='fk_polint_intermediaries_intermediaries_uid'), primary_key=True, nullable=False, index=True)
    placement = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    policy = relationship("Policy", back_populates="policy_intermediaries")
    intermediary = relationship("Intermediary", back_populates="policy_intermediaries")

    # return relationships from other models