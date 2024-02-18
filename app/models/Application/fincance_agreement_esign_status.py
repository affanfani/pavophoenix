from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime

from app.db.base import Base

class FinanceAgreementEsignStatus(Base):
    __tablename__ = "finance_agreement_esign_statuses"

    id = Column(Integer, primary_key=True, nullable=False)
    agreement_uid = Column(String(35), nullable=False, index=True)
    email = Column(String(128), nullable=False)
    event = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)