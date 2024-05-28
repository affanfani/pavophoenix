import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Index, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Address(Base):
    __tablename__ = "addresses"

    address_uid = Column(String(35), primary_key=True, nullable=False)
    address1 = Column(String(255), nullable=False)
    address2 = Column(String(255), nullable=True)
    zip = Column(String(10), nullable=False)
    city = Column(String(100), nullable=False)
    state = Column(String(2), nullable=False)
    country = Column(String(2), nullable=False, default="US")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # return relationships from other models
    business_agencies = relationship("Agency", foreign_keys="[Agency.business_address_uid]", back_populates="business_address")
    mailing_agencies = relationship("Agency", foreign_keys="[Agency.mailing_address_uid]", back_populates="mailing_address")
    business_insureds = relationship("Insured", foreign_keys="[Insured.business_address_uid]", back_populates="business_address")
    mailing_insureds = relationship("Insured", foreign_keys="[Insured.mailing_address_uid]", back_populates="mailing_address")
    risk_insureds = relationship("Insured", foreign_keys="[Insured.risk_address_uid]", back_populates="risk_address")
    carriers = relationship("Carrier", back_populates="address")
    intermediaries = relationship("Intermediary", back_populates="address")

    # Composite indexes
    __table_args__ = (
        Index('idx_zip_state', 'zip', 'state'),
        Index('idx_address1_zip_state', 'address1', 'zip', 'state'),
    )