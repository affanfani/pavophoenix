from datetime import datetime

from sqlalchemy import Column, String, DateTime

from app.db.base import Base

class Carrier(Base):
    __tablename__ = "carriers"

    carrier_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    naic_code = Column(String(16), nullable=True)
    address_uid = Column(String(35), nullable=False)
    contact_uid = Column(String(35), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)