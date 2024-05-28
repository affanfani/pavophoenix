import pytz
from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ScopeLevel(Base):
    __tablename__ = "scope_levels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(35), nullable=False)
    allowed_scopes = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # return relationships from other models
    partners = relationship("Partner", back_populates="scope_level")