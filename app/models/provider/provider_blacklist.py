import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderBlacklist(Base):
    __tablename__ = "provider_blacklists"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_probla_providers_provider_uid'), nullable=False, index=True)
    record_uid = Column(String(35), nullable=False, index=True)
    base_table = Column(String(20), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_blacklists")
