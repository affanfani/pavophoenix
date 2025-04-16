import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Agency(Base):
    __tablename__ = "agencies"

    agency_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    mailing_address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_age_addresses_mailing_address_uid'), nullable=False)
    business_address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_age_addresses_business_address_uid'), nullable=False)
    contact_uid = Column(String(35), ForeignKey('contacts.contact_uid', name='fk_age_contacts_contact_uid'), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    business_address = relationship("Address", back_populates="business_agencies", foreign_keys=[business_address_uid])
    mailing_address = relationship("Address", back_populates="mailing_agencies", foreign_keys=[mailing_address_uid])
    contact = relationship("Contact", back_populates="agencies")

    # return relationships from other models
    applications = relationship("Application", back_populates="agency")
    provider_agencies = relationship("ProviderAgency", back_populates="agency")
    # provider_blacklists = relationship("ProviderBlacklist", back_populates="agency")