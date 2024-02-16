from datetime import datetime

from sqlalchemy import Column, String, DateTime
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

class Provider(Base):
    __tablename__ = "providers"

    provider_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    short_name = Column(String(32), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)