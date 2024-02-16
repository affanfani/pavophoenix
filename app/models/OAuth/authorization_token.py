from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime

from app.db.base import Base

class AuthorizationToken(Base):
    __tablename__ = "authorization_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True, unique=True)
    partner_uid = Column(String(35), nullable=False)
    token = Column(String(64), nullable=False, index=True)
    allowed_scopes = Column(String, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    refresh_token = Column(String(64), nullable=False, index=True)
    refresh_token_expires_at = Column(DateTime, nullable=False)
    refreshed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)