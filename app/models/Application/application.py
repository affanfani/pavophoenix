from datetime import datetime

from sqlalchemy import Column, String, Enum, DateTime, Boolean

from app.db.base import Base

class Application(Base):
    __tablename__ = "applications"

    application_uid = Column(String(35), primary_key=True, nullable=False)
    custom_guid = Column(String(64), nullable=False)
    application_type = Column(Enum('personal', 'commercial', name='applications_application_type_enum', create_type=False), nullable=False)
    partner_uid = Column(String(35), nullable=False, index=True)
    agency_uid = Column(String(35), nullable=False, index=True)
    insured_uid = Column(String(35), nullable=False, index=True)
    carrier_uid = Column(String(35), nullable=True, index=True)
    abandoned = Column(Boolean, default=False)
    broker_signature_email = Column(String(128), nullable=True)
    insured_signature_email = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)