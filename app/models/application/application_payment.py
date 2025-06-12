import pytz
from datetime import datetime

from sqlalchemy import DECIMAL, Column, Integer, String, Enum, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ApplicationPayment(Base):
    """
    This model represents the payments made for an application.
    There are differentt types of payments:
    - Down Payment: Initial payment made at the time of application.
    - Monthly Payment: Recurring payments made monthly.
    - Late Payment: Payments made after the due date.
    - Recurring Scheduled Payment: Indication that autopay has been setup for this application.
    """
    
    __tablename__ = "application_payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    application_id = Column(Integer, ForeignKey('applications.id', name='fk_apppay_applications_id'), nullable=False)
    quote_uid = Column(String(35), ForeignKey('quotes.quote_uid', name='fk_apppay_quotes_quote_uid'), nullable=False)
    endorsement_uid = Column(String(35), ForeignKey('endorsements.endorsement_uid', name='fk_apppay_endorsement_uid'), nullable=True)
    token_id = Column(String(50), nullable=True)
    transaction_id = Column(Integer, nullable=True)
    payment_method = Column(Enum('cc', 'ach', 'check', 'wire', 'other', name='apppay_payment_method_enum', create_type=False), nullable=False)
    payment_type = Column(
        Enum('down_payment', 'recurring_scheduled', 'monthly_payment', 'late_payment', name='apply_payment_type_enum', create_type=False),
        nullable=False,
        server_default='down_payment'
    )
    payment_status = Column(String(50), nullable=True)
    payment_status_date = Column(DateTime, nullable=True)
    schedule_id = Column(Integer, nullable=True)
    payment_amount = Column(DECIMAL(10,2), nullable=False)
    fees = Column(DECIMAL(10,2), nullable=False)
    paid_by = Column(String(128), nullable=True)
    created_by = Column(Integer, nullable=True)
    updated_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    application = relationship("Application", back_populates="application_payments")
    
    # return relationships from other models