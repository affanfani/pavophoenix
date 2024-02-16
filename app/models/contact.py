from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class Contact(Base):
    __tablename__ = "contacts"

    contact_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    contact_type_uid = Column(String(35), nullable=False)
    name = Column(String(128), nullable=True)
    email = Column(String(128), nullable=True)
    phone = Column(String(15), nullable=True)
    fax = Column(String(15), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)