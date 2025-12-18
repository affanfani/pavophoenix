from sqlalchemy import DECIMAL, Column, Integer, String, DateTime, ForeignKey, Numeric, func
from sqlalchemy.orm import relationship
from app.db.base import Base

class ApplicationDisbursement(Base):
    __tablename__ = "application_disbursements"

    id = Column(Integer, primary_key=True, autoincrement=True, nullable= False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False, index=True)

    amount = Column(DECIMAL(10,2), nullable=False)
    fees = Column(DECIMAL(10,2), nullable=True)
    payment_date = Column(DateTime, server_default=func.now())

    pay_to = Column(String(255), nullable=True)
    memo = Column(String(255), nullable=True)
    notes = Column(String(1024), nullable=True)
    policy_uid = Column(String(255), nullable=False)
    endorsement_uid = Column(String(255), nullable=True)

    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, nullable=True)

    deleted_by = Column(Integer, nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # Relationship back to application
    application = relationship("Application", back_populates="application_disbursements")
