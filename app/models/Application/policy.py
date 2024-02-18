from datetime import datetime

from sqlalchemy import Column, String, Integer, Enum, DateTime, Boolean

from app.db.base import Base

class Policy(Base):
    __tablename__ = "policies"

    policy_uid = Column(String(35), primary_key=True, nullable=False)
    application_uid = Column(String(35), nullable=False, index=True)
    is_endorsement = Column(Boolean, default=False)
    is_cancellation = Column(Boolean, default=False)
    carrier_uid = Column(String(35), nullable=True, index=True)
    policy_number = Column(String(64), nullable=True, index=True)
    line_of_business_uid = Column(String(35), nullable=False)
    effective_date = Column(DateTime, nullable=False)
    expiration_date = Column(DateTime, nullable=False)
    policy_term = Column(Integer, nullable=False)
    policy_term_unit = Column(Enum('days', 'months', 'years', name='policies_policy_term_unit_enum', create_type=False), nullable=False)
    premium = Column(Integer, nullable=False)
    minimum_earned_percent = Column(Integer, nullable=False)
    days_to_cancel = Column(Integer, nullable=True)
    has_short_rate_terms = Column(Boolean, default=False)
    has_filings = Column(Boolean, default=False)
    description = Column(String, nullable=True)
    custom_guid = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)



