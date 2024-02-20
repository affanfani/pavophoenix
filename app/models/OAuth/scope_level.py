from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship

from app.db.base import Base

class ScopeLevel(Base):
    __tablename__ = "scope_levels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(35), nullable=False)
    allowed_scopes = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)

    partners = relationship("Partner", back_populates="scope_level")