import pytz
from datetime import datetime

from sqlalchemy import Column, Integer, String, Enum, DateTime, Boolean, ForeignKey, func, sql
from sqlalchemy.orm import relationship

from app.db.base import Base

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    application_uid = Column(String(35), nullable=False)
    version_id = Column(Integer, nullable=False)
    custom_guid = Column(String(64), nullable=True)
    application_type = Column(Enum('Personal', 'Commercial', name='applications_application_type_enum', create_type=False), nullable=False)
    partner_uid = Column(String(35), ForeignKey('partners.partner_uid', name='fk_app_partners_partner_uid'), nullable=False, index=True)
    agency_uid = Column(String(35), ForeignKey('agencies.agency_uid', name='fk_app_agencies_agency_uid'), nullable=False, index=True)
    insured_uid = Column(String(35), ForeignKey('insureds.insured_uid', name='fk_app_insureds_insured_uid'), nullable=False, index=True)
    carrier_uid = Column(String(35), ForeignKey('carriers.carrier_uid', name='fk_app_carriers_carrier_uid'), nullable=True, index=True)
    abandoned = Column(Boolean, server_default='0')
    broker_signature_email = Column(String(128), nullable=True)
    insured_signature_email = Column(String(128), nullable=True)
    broker_email = Column(String(128), nullable=True)
    custom_amount = Column(Boolean, nullable=False, server_default=sql.expression.false())
    created_by = Column(Integer, nullable=True)
    confirmation_date = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    completed_by = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    partner = relationship("Partner", back_populates="applications")
    agency = relationship("Agency", back_populates="applications")
    insured = relationship("Insured", back_populates="applications")
    carrier = relationship("Carrier", back_populates="applications")

    # return relationships from other models
    application_fees = relationship("ApplicationFee", back_populates="application")
    application_statuses = relationship("ApplicationStatus", back_populates="application")
    application_payments = relationship("ApplicationPayment", back_populates="application")
    application_files = relationship("ApplicationFile", back_populates="application")
    policies = relationship("Policy", back_populates="application")
    quotes = relationship("Quote", back_populates="application")
    endorsements = relationship("Endorsement", back_populates="application")
    application_payment_fees = relationship("ApplicationPaymentFees", back_populates="application")
    notes = relationship("ApplicationNote", back_populates="application")
    application_disbursements = relationship("ApplicationDisbursement", back_populates="application")