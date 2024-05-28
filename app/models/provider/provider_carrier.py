import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderCarrier(Base):
    __tablename__ = "provider_carriers"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_procar_providers_provider_uid'), nullable=False, index=True)
    carrier_uid = Column(String(35), ForeignKey('carriers.carrier_uid', name='fk_procar_carriers_carrier_uid'), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    reference = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_carriers")
    carrier = relationship("Carrier", back_populates="provider_carriers")

    # return relationships from other models