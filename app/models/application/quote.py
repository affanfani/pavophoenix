import pytz
from datetime import datetime, timezone

from sqlalchemy import Column, String, Integer, DECIMAL, Enum, Date, DateTime, Boolean, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Quote(Base):
    __tablename__ = "quotes"

    quote_uid = Column(String(35), primary_key=True, nullable=False)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_quo_applications_id'), nullable=False, index=True)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_quo_providers_provider_uid'), nullable=False, index=True)
    quote_id = Column(String(35), nullable=True)
    endorsement_uid = Column(String(35), ForeignKey('endorsements.endorsement_uid', name='fk_quo_endorsement_uid'), nullable=True)
    apr = Column(DECIMAL(10,2), nullable=True)
    interest_rate = Column(DECIMAL(10,2), nullable=True)
    finance_charge = Column(DECIMAL(10,2), nullable=True)
    fee = Column(DECIMAL(10,2), nullable=True)
    due_at_signing = Column(DECIMAL(10,2), nullable=True)
    amount_financed = Column(DECIMAL(10,2), nullable=True)
    payment_amount = Column(DECIMAL(10,2), nullable=True)
    number_of_payments = Column(Integer, nullable=True)
    first_payment_due = Column(Date, nullable=True)
    external_identifiers = Column(Text, nullable=True)
    status = Column(Enum('created', 'selected', 'accepted', 'pendingApproval', 'activated', 'declined', 'error', 'submitted', name='quote_status_enum', create_type=False), default='created')
    status_details = Column(Text, nullable=True)
    quote_url = Column(Text, nullable=True)
    verified = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="quotes")
    provider = relationship("Provider", back_populates="quotes")
    endorsement = relationship("Endorsement", back_populates="quotes")

    # return relationships from other models
    #finance_agreements = relationship("FinanceAgreement", back_populates="quote")