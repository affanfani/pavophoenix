import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base


class ProviderAgencyCredentials(Base):
    __tablename__ = "provider_agency_credentials"

    provider_uid = Column(
        String(35),
        ForeignKey("providers.provider_uid", name="fk_proage_providers_provider_uid"),
        primary_key=True,
        nullable=False,
        index=True,
    )
    agency_uid = Column(
        String(35),
        ForeignKey("agencies.agency_uid", name="fk_proage_agencies_agency_uid"),
        primary_key=True,
        nullable=False,
        index=True,
    )
    username = Column(String(50), nullable=False, unique=True)
    password = Column(String(128), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
