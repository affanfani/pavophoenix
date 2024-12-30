from sqlalchemy import Column, Integer,DECIMAL, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base


class ApplicationPaymentFees(Base):
    __tablename__ = "application_payment_fees"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_pay_applications_id'), nullable=False, index=True)
    fee_id = Column(Integer, ForeignKey('fees.id', name='fk_apppayfee_fees_id'), primary_key=True, nullable=False)
    next_due_date = Column(DateTime, nullable=False)
    paid = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # Relationship with Application
    application = relationship("Application", back_populates="application_payment_fees")
    fee = relationship("Fee", back_populates="application_payment_fees")