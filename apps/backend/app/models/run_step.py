"""Run Step model."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class StepKind(str, enum.Enum):
    """Kind of step in an agent run."""

    LLM_CALL = "llm_call"
    TOOL_CALL = "tool_call"
    STATE_UPDATE = "state_update"
    FINAL = "final"


class StepStatus(str, enum.Enum):
    """Status of a step execution."""

    OK = "ok"
    ERROR = "error"
    SKIPPED = "skipped"


class RunStep(Base):
    """A single step within an agent run."""

    __tablename__ = "run_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_step_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("run_steps.id", ondelete="SET NULL"), nullable=True
    )
    index: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[StepKind] = mapped_column(
        Enum(StepKind, values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[StepStatus] = mapped_column(
        Enum(StepStatus, values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=StepStatus.OK,
        server_default="ok",
    )
    error: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    input_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    artifacts: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    raw: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="steps")
    parent_step: Mapped["RunStep"] = relationship(
        "RunStep", remote_side=[id], backref="child_steps"
    )
    feedbacks: Mapped[list["Feedback"]] = relationship(
        "Feedback", back_populates="step", cascade="all, delete-orphan"
    )

    # Indexes defined via __table_args__
    __table_args__ = (
        # Composite index for efficient querying of steps within a run
    )

    def __repr__(self) -> str:
        return f"<RunStep(id={self.id}, run_id={self.run_id}, index={self.index}, kind={self.kind})>"
