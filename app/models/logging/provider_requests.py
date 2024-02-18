from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime

from app.db.base import Base

class ProviderRequest(Base):
    __tablename__ = "provider_requests"

    request_id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), nullable=False, index=True)
    agreement_uid = Column(String(35), nullable=False, index=True)
    endpoint = Column(String(128), nullable=False)
    query_string = Column(String, nullable=True)
    request_data = Column(String, nullable=True)
    return_code = Column(Integer, nullable=False)
    response_data = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)