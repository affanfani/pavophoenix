import pytz
from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class FinanceAgreementEsignStatus(Base):
    __tablename__ = "finance_agreement_esign_statuses"

    id = Column(Integer, primary_key=True, nullable=False)
    agreement_uid = Column(String(35), ForeignKey('finance_agreements.agreement_uid', name='fk_finagresigstat_finance_agreements_agreement_id'), nullable=False, index=True)
    email = Column(String(128), nullable=True)
    event = Column(String(50), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    finance_agreement = relationship("FinanceAgreement", back_populates="finance_agreement_esign_statuses")

    # return relationships from other models