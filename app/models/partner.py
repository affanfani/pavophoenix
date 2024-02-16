from datetime import datetime

from sqlalchemy import Column, String, DateTime
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

class Partner(Base):
    __tablename__ = "partners"

    partner_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    partner_name = Column(String(128), nullable=False)
    short_name = Column(String(32), nullable=False)
    client_secret = Column(String(150))
    allowed_scopes = Column(JSONB, nullable=False, server_default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)