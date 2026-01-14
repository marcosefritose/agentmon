"""Feedback schemas for API requests and responses."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class FeedbackBase(BaseModel):
    """Base feedback schema."""

    score: int = Field(..., ge=1, le=5, description="Score from 1-5")
    labels: list[str] | None = None
    comment: str | None = None


class FeedbackCreate(FeedbackBase):
    """Schema for creating feedback."""

    pass


class FeedbackResponse(FeedbackBase):
    """Schema for feedback response."""

    id: int
    run_id: UUID
    step_id: UUID | None = None
    reviewer_user_id: int
    reviewer_email: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FeedbackSummary(BaseModel):
    """Summary of feedback for a run or step."""

    count: int
    avg_score: float | None = None
    score_distribution: dict[int, int] = {}
    top_labels: list[tuple[str, int]] = []
