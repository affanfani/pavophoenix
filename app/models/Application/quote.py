from datetime import datetime

from sqlalchemy import Column, String, Integer, DECIMAL, Enum, Date, DateTime, Boolean

from app.db.base import Base

class Quote(Base):
    __tablename__ = "quotes"

    quote_uid = Column(String(35), primary_key=True, nullable=False)
    application_uid = Column(String(35), nullable=False, index=True)
    provider_uid = Column(String(35), nullable=False, index=True)
    apr = Column(DECIMAL(10,2), nullable=True)
    interest_rate = Column(DECIMAL(10,2), nullable=True)
    interest = Column(DECIMAL(10,2), nullable=True)
    fee = Column(DECIMAL(10,2), nullable=True)
    due_at_signing = Column(DECIMAL(10,2), nullable=True)
    amount_financed = Column(DECIMAL(10,2), nullable=True)
    payment_amount = Column(DECIMAL(10,2), nullable=True)
    number_of_payments = Column(Integer, nullable=True)
    first_payment_due = Column(Date, nullable=True)
    external_identifiers = Column(String, nullable=True)
    status = Column(Enum('created', 'accepted', 'declined', 'error', name='quotes_status_enum', create_type=False), default=False)
    status_details = Column(String, nullable=True)
    verified = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)