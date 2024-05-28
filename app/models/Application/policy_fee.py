import pytz
from datetime import datetime

from sqlalchemy import Column, String, DECIMAL, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class PolicyFee(Base):
    __tablename__ = "policy_fees"

    policy_uid = Column(String(35), ForeignKey('policies.policy_uid', name='fk_polfee_policies_policy_uid'), primary_key=True, nullable=False)
    fee_type_id = Column(Integer, ForeignKey('fee_types.id', name='fk_polfee_fee_types_id'), primary_key=True, nullable=False)
    amount = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    fee_type = relationship("FeeType", back_populates="policy_fees")
    policy = relationship("Policy", back_populates="policy_fees")
    
    # return relationships from other models