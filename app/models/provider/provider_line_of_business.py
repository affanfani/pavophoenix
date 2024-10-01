import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Text, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class ProviderLineOfBusiness(Base):
    __tablename__ = "provider_lines_of_business"

    id = Column(Integer, primary_key=True, nullable=False)
    provider_uid = Column(String(35), ForeignKey('providers.provider_uid', name='fk_prolob_providers_provider_uid'), nullable=False, index=True)
    line_of_business_uid = Column(String(35), ForeignKey('lines_of_business.line_of_business_uid', name='fk_prolob_lob_line_of_business_uid'), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    provider = relationship("Provider", back_populates="provider_lines_of_business")
    line_of_business = relationship("LineOfBusiness", back_populates="provider_lines_of_business")

    # return relationships from other models