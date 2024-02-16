from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class Insured(Base):
    __tablename__ = "Insureds"

    insured_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    dba = Column(String(128), nullable=True)
    business_address_uid = Column(String(35), nullable=False)
    mailing_address_uid = Column(String(35), nullable=True)
    risk_address_uid = Column(String(35), nullable=False)
    contact_uid = Column(String(35), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)