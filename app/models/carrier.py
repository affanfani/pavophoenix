from sqlalchemy import Column, String, DateTime, ForeignKey, func, Boolean
from sqlalchemy.orm import relationship

from app.db.base import Base

class Carrier(Base):
    __tablename__ = "carriers"

    carrier_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    naic_code = Column(String(16), nullable=True)
    approved = Column(Boolean, nullable=False, default=False)
    city = Column(String(64), nullable=True) # In case we only have city and state but not the full address
    state = Column(String(2), nullable=True) # In case we only have city and state but not the full address
    address_uid = Column(String(35), ForeignKey('addresses.address_uid', name='fk_car_addresses_address_uid'), nullable=True)
    contact_uid = Column(String(35), ForeignKey('contacts.contact_uid', name='fk_car_contacts_contact_uid'), nullable=True)
    created_at = Column(DateTime, server_default=func.now())    
    updated_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    approved = Column(Boolean, default=False)

    # relationships with other models
    address = relationship("Address", back_populates="carriers")
    contact = relationship("Contact", back_populates="carriers")
    
    # return relationships from other models
    applications = relationship("Application", back_populates="carrier")
    policies = relationship("Policy", back_populates="carrier")
    provider_carriers = relationship("ProviderCarrier", back_populates="carrier")