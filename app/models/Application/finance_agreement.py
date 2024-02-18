from datetime import datetime

from sqlalchemy import Column, String, Enum, DateTime, Boolean

from app.db.base import Base

class FinanceAgreement(Base):
    __tablename__ = "finance_agreements"

    agreement_uid = Column(String(35), primary_key=True, nullable=False)
    application_uid = Column(String(35), nullable=False, index=True)
    quote_uid = Column(String(35), nullable=False, index=True)
    agreement = Column(String, nullable=True)
    esign_platform = Column(String(255), nullable=False)
    esign_document_id = Column(String(255), nullable=False)
    insured_email = Column(String(128), nullable=False)
    broker_email = Column(String(128), nullable=False)
    status = Column(Enum('created', 'insured_signed', 'completed', 'activated', 'voided', name='fa_status_enum', create_type=False), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)






