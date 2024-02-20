from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, Integer, DateTime
from sqlalchemy.orm import relationship

from app.db.base import Base

class Partner(Base):
    __tablename__ = "partners"

    partner_uid = Column(String(35), primary_key=True, nullable=False)
    name = Column(String(128), nullable=False)
    short_name = Column(String(32), nullable=False)
    client_secret = Column(String(150))
    scope_level_id = Column(Integer, ForeignKey('scope_levels.id'))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

    scope_level = relationship("ScopeLevel", back_populates="partners")