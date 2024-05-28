import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Insured(Base):
    __tablename__ = "insureds"

    insured_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    dba = Column(String(128), nullable=True)
    business_address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_ins_addresses_businessaddress_uid'), nullable=False)
    mailing_address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_ins_addresses_mailingaddress_uid'), nullable=True)
    risk_address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_ins_addresses_riskaddress_uid'), nullable=False)
    contact_uid = Column(String(35), ForeignKey('contacts.contact_uid', name='fk_ins_contacts_contact_uid'), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    business_address = relationship("Address", back_populates="business_insureds", foreign_keys=[business_address_uid])
    mailing_address = relationship("Address", back_populates="mailing_insureds", foreign_keys=[mailing_address_uid])
    risk_address = relationship("Address", back_populates="risk_insureds", foreign_keys=[risk_address_uid])
    contact = relationship("Contact", back_populates="insureds")

    # return relationships from other models
    applications = relationship("Application", back_populates="insured")