from datetime import datetime

from sqlalchemy import Column, String, DECIMAL, DateTime

from app.db.base import Base

class ApplicationFee(Base):
    __tablename__ = "application_fees"

    application_fee_uid = Column(String(35), primary_key=True, nullable=False, unique=True)
    application_uid = Column(String(35), nullable=False, index=True)
    fee_type_uid = Column(String(35), nullable=False, index=True)
    amount = Column(DECIMAL(10,2), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    deleted_at = Column(DateTime, nullable=True)