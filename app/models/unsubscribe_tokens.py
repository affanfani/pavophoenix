from sqlalchemy import Column, String, Boolean, DateTime, func, Integer
from app.db.base import Base


class UnsubscribeToken(Base):
    __tablename__ = "unsubscribe_tokens"

    id = Column(Integer, primary_key=True, nullable=False, autoincrement=True)
    email = Column(String(128), nullable=True)
    token = Column(String(64), primary_key=True, nullable=False, index=True)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    deleted_at = Column(DateTime, nullable=True)

