from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Provider(Base):
    __tablename__ = "providers"

    provider_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    short_name = Column(String(32), nullable=False)
    last_agency_reference = Column(String(128), nullable=True)
    accepts_new_quotes = Column(Boolean, default=False)
    active = Column(Boolean, default=False)
    references = Column(Text, nullable=True)
    max_cc_payment_amount = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models

    # return relationships from other models
    quotes = relationship("Quote", back_populates="provider")
    provider_requests = relationship("ProviderRequest", back_populates="provider")
    provider_agencies = relationship("ProviderAgency", back_populates="provider")
    provider_blacklists = relationship("ProviderBlacklist", back_populates="provider")
    provider_carriers = relationship("ProviderCarrier", back_populates="provider")
    provider_intermediaries = relationship("ProviderIntermediary", back_populates="provider")
    provider_lines_of_business = relationship("ProviderLineOfBusiness", back_populates="provider")
