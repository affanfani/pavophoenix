import pytz
from datetime import datetime

from sqlalchemy import Column, String, DECIMAL, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class EndorsementPolicyFee(Base):
    __tablename__ = "endorsement_policy_fees"

    endorsement_policy_id = Column(Integer, ForeignKey('endorsement_policies.id', name='fk_endpolfee_endorsement_policies_id'), primary_key=True, nullable=False)
    fee_id = Column(Integer, ForeignKey('fees.id', name='fk_endpolfee_fees_id'), primary_key=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    fee = relationship("Fee", back_populates="endorsement_policy_fees")
    endorsement_policy = relationship("EndorsementPolicy", back_populates="endorsement_policy_fees")
    
    # return relationships from other models