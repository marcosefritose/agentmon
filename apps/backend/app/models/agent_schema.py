"""Agent Schema model for versioned agent schemas."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class AgentSchema(Base, TimestampMixin):
    """Versioned schema for an agent."""

    __tablename__ = "agent_schemas"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(
        ForeignKey("agents.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    schema_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    json_schema: Mapped[dict] = mapped_column(JSONB, nullable=False)

    # Relationships
    agent: Mapped["Agent"] = relationship("Agent", back_populates="schemas")
    runs: Mapped[list["AgentRun"]] = relationship(
        "AgentRun", back_populates="agent_schema"
    )

    def __repr__(self) -> str:
        return f"<AgentSchema(id={self.id}, agent_id={self.agent_id}, version={self.version})>"
