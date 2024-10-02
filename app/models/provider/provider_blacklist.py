import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderBlacklist(Base):
    __tablename__ = "provider_blacklists"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_probla_providers_provider_uid'), nullable=False, index=True)
    agency_uid = Column(String(35), ForeignKey('agencies.agency_uid', name='fk_probla_agencies_agency_uid'), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_blacklists")
    agency = relationship("Agency", back_populates="provider_blacklists")

    # return relationships from other models