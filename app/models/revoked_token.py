from sqlalchemy import Column, DateTime, String
from database import Base


class RevokedToken(Base):
    """JWT revogado no logout. Fica guardado até expirar."""

    __tablename__ = "revoked_tokens"

    jti = Column(String(64), primary_key=True)
    expires_at = Column(DateTime, nullable=False)
