import pytz
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, Integer, DateTime, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Partner(Base):
    __tablename__ = "partners"

    partner_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    short_name = Column(String(32), nullable=False)
    client_secret = Column(String(150), nullable=False)
    scope_level_id = Column(Integer, ForeignKey('scope_levels.id', name='fk_par_scope_levels_id'), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    scope_level = relationship("ScopeLevel", back_populates="partners")

    # return relationships from other models
    applications = relationship("Application", back_populates="partner")
    authorization_tokens = relationship("AuthorizationToken", back_populates="partner")
    partner_requests = relationship("PartnerRequest", back_populates="partner")