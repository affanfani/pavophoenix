import pytz
from datetime import datetime

from sqlalchemy import DECIMAL, Column, String, Integer, Enum, DateTime, Boolean, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Policy(Base):
    __tablename__ = "policies"

    policy_uid = Column(String(35), primary_key=True, nullable=False)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_pol_applications_id'), nullable=False, index=True)
    is_endorsement = Column(Boolean, default=False)
    is_cancellation = Column(Boolean, default=False)
    carrier_uid = Column(String(35), ForeignKey('carriers.carrier_uid', name='fk_pol_carriers_carrier_uid'), nullable=True, index=True)
    policy_number = Column(String(64), nullable=True, index=True)
    line_of_business_uid = Column(String(35), ForeignKey('lines_of_business.line_of_business_uid', name='fk_pol_lob_line_of_business_uid'), nullable=False)
    effective_date = Column(DateTime, nullable=False)
    expiration_date = Column(DateTime, nullable=False)
    policy_term = Column(Integer, nullable=False)
    policy_term_unit = Column(Enum('days', 'months', 'years', name='policies_policy_term_unit_enum', create_type=False), nullable=False)
    premium = Column(DECIMAL(10,2), nullable=False)
    minimum_earned_percent = Column(DECIMAL(10,2), nullable=False)
    days_to_cancel = Column(Integer, nullable=True)
    has_short_rate_terms = Column(Boolean, default=False)
    has_filings = Column(Boolean, default=False)
    auditable_policy = Column(Boolean, default=False)
    direct_appointment = Column(Boolean, default=False)
    description = Column(Text, nullable=True)
    custom_guid = Column(String(64), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="policies")
    carrier = relationship("Carrier", back_populates="policies")
    line_of_business = relationship("LineOfBusiness", back_populates="policies")

    # return relationships from other models
    policy_fees = relationship("PolicyFee", back_populates="policy")
    policy_intermediaries = relationship("PolicyIntermediary", back_populates="policy")
    endorsement_policies = relationship("EndorsementPolicy", back_populates="policy")

    def to_dict(self):
        return {
            'policy_uid': self.policy_uid,
            'application_id': self.application_id,
            'is_endorsement': self.is_endorsement,
            'is_cancellation': self.is_cancellation,
            'carrier_uid': self.carrier_uid,
            'policy_number': self.policy_number,
            'line_of_business_uid': self.line_of_business_uid,
            'effective_date': self.effective_date,
            'expiration_date': self.expiration_date,
            'policy_term': self.policy_term,
            'policy_term_unit': self.policy_term_unit,
            'premium': self.premium,
            'minimum_earned_percent': self.minimum_earned_percent,
            'days_to_cancel': self.days_to_cancel,
            'has_short_rate_terms': self.has_short_rate_terms,
            'has_filings': self.has_filings,
            'auditable_policy': self.auditable_policy,
            'description': self.description,
            'custom_guid': self.custom_guid,
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'deleted_at': self.deleted_at
        }