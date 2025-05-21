import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, ForeignKey, Boolean, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Intermediary(Base):
    __tablename__ = "intermediaries"

    intermediary_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    city = Column(String(64), nullable=True) # In case we only have city and state but not the full address
    state = Column(String(2), nullable=True) # In case we only have city and state but not the full address
    address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_int_addresses_address_uid'), nullable=True)
    contact_uid = Column(String(35), ForeignKey('contacts.contact_uid', name='fk_int_contacts_contact_uid'), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime(timezone=True),  onupdate=func.now())
    deleted_at = Column(DateTime, nullable=True)
    approved = Column(Boolean, default=False)

    # relationships with other models
    address = relationship("Address", back_populates="intermediaries")
    contact = relationship("Contact", back_populates="intermediaries")

    # return relationships from other models
    policy_intermediaries = relationship("PolicyIntermediary", back_populates="intermediary")
    provider_intermediaries = relationship("ProviderIntermediary", back_populates="intermediary")