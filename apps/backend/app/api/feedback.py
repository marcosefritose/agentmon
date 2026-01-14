"""Feedback API routes."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core import CurrentUser, DbSession
from app.models import AgentRun, Feedback, RunStep, UserRole
from app.schemas import FeedbackCreate, FeedbackResponse

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post(
    "/runs/{run_id}",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_run_feedback(
    run_id: UUID,
    feedback_data: FeedbackCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    """Create feedback for a run."""
    # Verify run exists
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    feedback = Feedback(
        run_id=run_id,
        step_id=None,
        reviewer_user_id=current_user.id,
        score=feedback_data.score,
        labels=feedback_data.labels,
        comment=feedback_data.comment,
    )
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)

    return FeedbackResponse(
        id=feedback.id,
        run_id=feedback.run_id,
        step_id=feedback.step_id,
        reviewer_user_id=feedback.reviewer_user_id,
        reviewer_email=current_user.email,
        score=feedback.score,
        labels=feedback.labels,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )


@router.post(
    "/steps/{step_id}",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_step_feedback(
    step_id: UUID,
    feedback_data: FeedbackCreate,
    db: DbSession,
    current_user: CurrentUser,
):
    """Create feedback for a step."""
    # Verify step exists
    result = await db.execute(select(RunStep).where(RunStep.id == step_id))
    step = result.scalar_one_or_none()
    if not step:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Step not found"
        )

    feedback = Feedback(
        run_id=step.run_id,
        step_id=step_id,
        reviewer_user_id=current_user.id,
        score=feedback_data.score,
        labels=feedback_data.labels,
        comment=feedback_data.comment,
    )
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)

    return FeedbackResponse(
        id=feedback.id,
        run_id=feedback.run_id,
        step_id=feedback.step_id,
        reviewer_user_id=feedback.reviewer_user_id,
        reviewer_email=current_user.email,
        score=feedback.score,
        labels=feedback.labels,
        comment=feedback.comment,
        created_at=feedback.created_at,
    )


@router.get("/runs/{run_id}", response_model=list[FeedbackResponse])
async def get_run_feedback(
    run_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get all feedback for a run."""
    # Verify run exists
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    # Get feedback - admins see all, reviewers see only their own
    query = select(Feedback).where(Feedback.run_id == run_id)
    if current_user.role != UserRole.ADMIN:
        query = query.where(Feedback.reviewer_user_id == current_user.id)

    result = await db.execute(query.order_by(Feedback.created_at.desc()))
    feedbacks = result.scalars().all()

    return [
        FeedbackResponse(
            id=f.id,
            run_id=f.run_id,
            step_id=f.step_id,
            reviewer_user_id=f.reviewer_user_id,
            reviewer_email=(
                current_user.email if f.reviewer_user_id == current_user.id else None
            ),
            score=f.score,
            labels=f.labels,
            comment=f.comment,
            created_at=f.created_at,
        )
        for f in feedbacks
    ]
