from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class Agency(Base):
    __tablename__ = "agencies"

    agency_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    mailing_address_uid = Column(String(35), nullable=False)
    business_address_uid = Column(String(35), nullable=False)
    contact_uid = Column(String(35), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)