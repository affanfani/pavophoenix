from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class ContactType(Base):
    __tablename__ = "contact_types"

    contact_type_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    name = Column(String(50), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)