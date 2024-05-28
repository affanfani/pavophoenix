import pytz
from datetime import datetime

from sqlalchemy import Column, String, Enum, DateTime, Boolean, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class FinanceAgreement(Base):
    __tablename__ = "finance_agreements"

    agreement_uid = Column(String(35), primary_key=True, nullable=False)
    application_uid = Column(String(35), ForeignKey('applications.application_uid', name='fk_finagr_applications_application_uid'), nullable=False, index=True)
    quote_uid = Column(String(35), ForeignKey('quotes.quote_uid', name='fk_finagr_quotes_quote_uid'), nullable=False, index=True)
    agreement = Column(Text, nullable=True)
    esign_platform = Column(String(255), nullable=False)
    esign_document_id = Column(String(255), nullable=False)
    insured_email = Column(String(128), nullable=True)
    broker_email = Column(String(128), nullable=True)
    status = Column(Enum('created', 'insured_signed', 'completed', 'activated', 'voided', name='fa_status_enum', create_type=False), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="finance_agreements")
    quote = relationship("Quote", back_populates="finance_agreements")

    # return relationships from other models
    finance_agreement_esign_statuses = relationship("FinanceAgreementEsignStatus", back_populates="finance_agreement")