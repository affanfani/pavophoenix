from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, ForeignKey, String, DateTime, Integer, func, sql
from sqlalchemy.orm import relationship

from app.db.base import Base

class AcceptedQuote(Base):
    __tablename__ = "accepted_quotes"
    __table_args__ = {'schema': 'portal'}

    id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    application_uid = Column(String(35), nullable=False, index=True)
    quote_uid = Column(String(35), nullable=False, index=True)
    broker_signature_id = Column(Integer,ForeignKey('signatures.id', name='fk_aqu_broker_sign_id'), nullable=True)
    insured_signature_id = Column(Integer,ForeignKey('signatures.id', name='fk_aqu_insured_sign_id'), nullable=True)
    pfa_signed = Column(Boolean, nullable=False, server_default=sql.expression.false())
    dp_collected = Column(Boolean, nullable=True, server_default=sql.expression.false())
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models

    