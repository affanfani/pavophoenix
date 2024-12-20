from sqlalchemy import Column, Integer,DECIMAL, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base


class ApplicationPaymentFees(Base):
    __tablename__ = "application_payment_fees"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_quo_applications_id'), nullable=False, index=True)
    fee_type = Column(
        Enum('late', 'cancel', name='apply_fee_type_enum', create_type=False),
        nullable=False,
    )
    amount =Column(DECIMAL(10,2), nullable=False)
    next_due_date = Column(DateTime, nullable=False)
    paid = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="application_payment_fees")