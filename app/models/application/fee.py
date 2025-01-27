import pytz
from datetime import datetime

from sqlalchemy import Column, String, DECIMAL, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Fee(Base):
    __tablename__ = "fees"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    fee_type_id = Column(Integer, ForeignKey('fee_types.id', name='fk_polfee_fee_types_id'), nullable=False)
    amount = Column(DECIMAL(10,2), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    fee_type = relationship("FeeType", back_populates="fees")
    
    # return relationships from other models
    policy_fees = relationship("PolicyFee", back_populates="fee")
    application_fees = relationship("ApplicationFee", back_populates="fee")
    endorsement_policy_fees = relationship("EndorsementPolicyFee", back_populates="fee")
    application_payment_fees = relationship("ApplicationPaymentFees", back_populates="fee")