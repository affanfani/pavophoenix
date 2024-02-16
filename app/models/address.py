from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class Address(Base):
    __tablename__ = "addresses"

    address_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    address1 = Column(String(255), nullable=False)
    address2 = Column(String(255), nullable=True)
    zip = Column(String(10), nullable=False)
    city = Column(String(100), nullable=False)
    state = Column(String(2), nullable=False)
    country = Column(String(2), nullable=False, default="US")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)