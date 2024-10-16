import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text, func, Boolean, sql
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderAgency(Base):
    __tablename__ = "provider_agencies"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_proage_providers_provider_uid'), nullable=False, index=True)
    agency_uid = Column(String(35), ForeignKey('agencies.agency_uid', name='fk_proage_agencies_agency_uid'), nullable=False, index=True)
    reference = Column(Text, nullable=False)
    username = Column(String(50), nullable=True)
    password = Column(String(128), nullable=True)
    finance_broker_fee_approval = Column(Boolean, nullable=False, server_default=sql.expression.false())
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_agencies")
    agency = relationship("Agency", back_populates="provider_agencies")

    # return relationships from other models