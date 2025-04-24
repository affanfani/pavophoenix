import pytz
from datetime import datetime

from sqlalchemy import Column, String, Integer, Enum, DateTime, Text, JSON

from app.db.base import Base

class Audit(Base):
    __tablename__ = "audit"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    table_name = Column(String(50), nullable=False)
    record_uid = Column(String(35), nullable=False)
    action = Column(Enum('insert', 'update', 'delete', name='audit_action_enum', create_type=False), nullable=False)
    timestamp = Column(DateTime, default=datetime.now(pytz.utc), nullable=False)
    user_id = Column(String(50), nullable=False)
    old_values = Column(JSON, nullable=False)
    new_values = Column(JSON, nullable=False)
    process = Column(Text, nullable=False)