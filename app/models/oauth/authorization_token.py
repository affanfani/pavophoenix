import pytz
from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class AuthorizationToken(Base):
    __tablename__ = "authorization_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    partner_uid = Column(String(35), ForeignKey('partners.partner_uid', name='fk_auth_partners_partner_uid'), nullable=False)
    token = Column(String(64), nullable=False, index=True)
    allowed_scopes = Column(Text, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    refresh_token = Column(String(64), nullable=False, index=True)
    refresh_token_expires_at = Column(DateTime, nullable=True)
    refreshed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    partner = relationship("Partner", back_populates="authorization_tokens")

    