"""Augmented Run model for post-run enrichment."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AugmentedRun(Base):
    """Augmented data for a run (ontology mapping + summaries)."""

    __tablename__ = "augmented_runs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    ontology: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    summaries: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="augmented_run")

    def __repr__(self) -> str:
        return f"<AugmentedRun(id={self.id}, run_id={self.run_id})>"
