import pytz
from datetime import datetime

from sqlalchemy import Column, String, Integer, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class PartnerRequest(Base):
    __tablename__ = "partner_requests"

    request_uid = Column(String(35), primary_key=True, nullable=False)
    partner_uid = Column(String(35), ForeignKey('partners.partner_uid', name='fk_parreq_partners_partner_uid'), nullable=False, index=True)
    endpoint = Column(String(128), nullable=False)
    query_string = Column(Text, nullable=True)
    method = Column(String(8), nullable=False)
    request_data = Column(Text, nullable=True)
    return_code = Column(Integer, nullable=True)
    response_data = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    partner = relationship("Partner", back_populates="partner_requests")