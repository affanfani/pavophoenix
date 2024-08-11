import pytz
from datetime import datetime

from sqlalchemy import DECIMAL, Column, String, Integer, Enum, DateTime, Boolean, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class EndorsementPolicy(Base):
    __tablename__ = "endorsement_policies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    endorsement_uid = Column(String(35), ForeignKey('endorsements.endorsement_uid', name='fk_endpol_endorsements_endorsement_uid'), nullable=False, index=True)
    policy_uid = Column(String(35), ForeignKey('policies.policy_uid', name='fk_endpol_policies_policy_uid'), nullable=False, index=True)
    is_cancellation = Column(Boolean, default=False)
    effective_date = Column(DateTime, nullable=False)
    premium = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    endorsement = relationship("Endorsement", back_populates="endorsement_policies")
    policy = relationship("Policy", back_populates="endorsement_policies")

    # return relationships from other models
    endorsement_policy_fees = relationship("EndorsementPolicyFee", back_populates="endorsement_policy")

