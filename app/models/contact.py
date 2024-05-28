import pytz
from datetime import datetime

from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import relationship

from app.db.base import Base

class Contact(Base):
    __tablename__ = "contacts"

    contact_uid = Column(String(35), primary_key=True, nullable=False)
    contact_type_id = Column(Integer, ForeignKey('contact_types.id', name='fk_con_contact_types_id'), nullable=False)
    name = Column(String(128), nullable=True)
    email = Column(String(128), nullable=True)
    phone = Column(String(15), nullable=True)
    fax = Column(String(15), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime,  nullable=True)
    deleted_at = Column(DateTime, nullable=True)

    # relationships with other models
    contact_type = relationship("ContactType", back_populates="contacts")
    
    # return relationships from other models
    agencies = relationship("Agency", back_populates="contact")
    insureds = relationship("Insured", back_populates="contact")
    carriers = relationship("Carrier", back_populates="contact")
    intermediaries = relationship("Intermediary", back_populates="contact")