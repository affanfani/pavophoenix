from sqlalchemy import Column, String, DateTime, Integer, Text, Float, func

from app.db.base import Base


class APILog(Base):
    __tablename__ = "api_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    log_uid = Column(String(35), nullable=False, unique=True, index=True)
    api_name = Column(String(50), nullable=False, index=True)
    endpoint = Column(String(2000), nullable=False)
    method = Column(String(10), nullable=False)
    request_data = Column(Text, nullable=True)
    request_headers = Column(Text, nullable=True)
    request_time = Column(DateTime, nullable=False)
    status_code = Column(Integer, nullable=True)
    response_data = Column(Text, nullable=True)
    runtime_error = Column(Text, nullable=True)
    execution_time = Column(Float, nullable=True)
    response_time = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
