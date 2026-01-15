"""Run and Step schemas for API requests and responses."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.models.agent_run import RunStatus
from app.models.run_step import StepKind, StepStatus


class StepErrorSchema(BaseModel):
    """Structured error information for a step."""

    type: str
    message: str
    details: dict[str, Any] | None = None


class RunStepBase(BaseModel):
    """Base run step schema."""

    kind: StepKind
    name: str
    status: StepStatus = StepStatus.OK
    error: StepErrorSchema | None = None
    input_preview: str | None = None
    output_preview: str | None = None
    state_snapshot: dict | None = None
    artifacts: dict | None = None
    meta: dict | None = None


class RunStepResponse(RunStepBase):
    """Schema for run step response."""

    id: UUID
    run_id: UUID
    parent_step_id: UUID | None = None
    index: int
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    # Computed fields
    phase: str | None = None  # Extracted from name prefix
    duration_ms: int | None = None  # Computed from started_at/finished_at
    # Inline feedback summary
    feedback_count: int = 0
    avg_score: float | None = None

    model_config = {"from_attributes": True}


class RunStepDetailResponse(RunStepResponse):
    """Detailed run step response with raw data."""

    raw: dict | None = None
    feedbacks: list["FeedbackResponse"] = []

    model_config = {"from_attributes": True}


class AugmentedRunResponse(BaseModel):
    """Schema for augmented run data."""

    ontology: dict
    summaries: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentRunBase(BaseModel):
    """Base agent run schema."""

    input_preview: str | None = None
    output_preview: str | None = None


class AgentRunResponse(AgentRunBase):
    """Schema for agent run response."""

    id: UUID
    agent_id: int
    agent_schema_id: int | None = None
    status: RunStatus
    started_at: datetime | None = None
    finished_at: datetime | None = None
    trace_id: str | None = None
    error: str | None = None
    created_at: datetime
    # Summary stats
    steps_count: int = 0
    feedback_count: int = 0
    avg_score: float | None = None

    model_config = {"from_attributes": True}


class AgentRunDetailResponse(AgentRunResponse):
    """Detailed agent run response."""

    augmented: AugmentedRunResponse | None = None
    steps: list[RunStepResponse] = []
    feedbacks: list["FeedbackResponse"] = []

    model_config = {"from_attributes": True}


class RunListResponse(BaseModel):
    """Paginated list of runs."""

    items: list[AgentRunResponse]
    total: int
    limit: int
    offset: int


# Available models - fast, cheap, and stable
AVAILABLE_MODELS = [
    "openrouter/auto",  # OpenRouter auto-routing to fast OSS models
    "openai/gpt-4o-mini",
    "anthropic/claude-3-haiku",
    "google/gemini-flash-1.5",
]

DEFAULT_MODEL = "openrouter/auto"


class ExecuteRunRequest(BaseModel):
    """Request body for executing an agent run."""

    query: str
    model: str = DEFAULT_MODEL
    config: dict | None = None


class ExecuteRunResponse(BaseModel):
    """Response for execute run endpoint."""

    run_id: UUID
    status: RunStatus
    message: str


# Import here to avoid circular imports
from app.schemas.feedback import FeedbackResponse

RunStepDetailResponse.model_rebuild()
AgentRunDetailResponse.model_rebuild()
