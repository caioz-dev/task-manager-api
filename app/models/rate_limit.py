from sqlalchemy import Column, DateTime, Integer, String
from database import Base


class RateLimitAttempt(Base):
    """Tentativa registrada para o limite de requisições (vale para todas as instâncias)."""

    __tablename__ = "rate_limit_attempts"

    id = Column(Integer, primary_key=True, index=True)
    kind = Column(String(30), nullable=False, index=True)
    key = Column(String(100), nullable=False, index=True)
    attempted_at = Column(DateTime, nullable=False, index=True)
