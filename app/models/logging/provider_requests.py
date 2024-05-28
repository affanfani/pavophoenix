import pytz
from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderRequest(Base):
    __tablename__ = "provider_requests"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_proreq_providers_provider_uid'), nullable=False, index=True)
    endpoint = Column(String(128), nullable=False)
    query_string = Column(Text, nullable=True)
    request_data = Column(Text, nullable=True)
    return_code = Column(Integer, nullable=False)
    response_data = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_requests")