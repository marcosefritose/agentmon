"""Steps API routes."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core import CurrentUser, DbSession
from app.models import Feedback, RunStep
from app.schemas import RunStepDetailResponse

router = APIRouter(prefix="/steps", tags=["steps"])


@router.get("/{step_id}", response_model=RunStepDetailResponse)
async def get_step(
    step_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get a specific step with full details."""
    result = await db.execute(
        select(RunStep)
        .where(RunStep.id == step_id)
        .options(selectinload(RunStep.feedbacks).selectinload(Feedback.reviewer))
    )
    step = result.scalar_one_or_none()
    if not step:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Step not found"
        )

    feedbacks = [
        {
            "id": f.id,
            "run_id": f.run_id,
            "step_id": f.step_id,
            "reviewer_user_id": f.reviewer_user_id,
            "reviewer_email": f.reviewer.email if f.reviewer else None,
            "score": f.score,
            "labels": f.labels,
            "comment": f.comment,
            "created_at": f.created_at,
        }
        for f in step.feedbacks
    ]

    # Extract phase from step name
    phase = step.name.split(".")[0] if "." in step.name else None

    # Compute duration in milliseconds
    duration_ms = None
    if step.started_at and step.finished_at:
        duration_ms = int((step.finished_at - step.started_at).total_seconds() * 1000)

    return RunStepDetailResponse(
        id=step.id,
        run_id=step.run_id,
        parent_step_id=step.parent_step_id,
        index=step.index,
        kind=step.kind,
        name=step.name,
        status=step.status,
        error=step.error,
        input_preview=step.input_preview,
        output_preview=step.output_preview,
        state_snapshot=step.state_snapshot,
        artifacts=step.artifacts,
        meta=step.meta,
        raw=step.raw,
        started_at=step.started_at,
        finished_at=step.finished_at,
        created_at=step.created_at,
        phase=phase,
        duration_ms=duration_ms,
        feedback_count=len(feedbacks),
        avg_score=(
            sum(f["score"] for f in feedbacks) / len(feedbacks) if feedbacks else None
        ),
        feedbacks=feedbacks,
    )
