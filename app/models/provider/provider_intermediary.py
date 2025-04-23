import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderIntermediary(Base):
    __tablename__ = "provider_intermediaries"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_proint_providers_provider_uid'), nullable=False, index=True)
    intermediary_uid = Column(String(35), ForeignKey('intermediaries.intermediary_uid', name='fk_proint_intermediaries_intermediary_uid'), nullable=False, index=True)
    name = Column(String(128), nullable=True)
    reference = Column(Text, nullable=False)
    username = Column(String(50), nullable=True)
    password = Column(String(128), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_intermediaries")
    intermediary = relationship("Intermediary", back_populates="provider_intermediaries")

    # return relationships from other models