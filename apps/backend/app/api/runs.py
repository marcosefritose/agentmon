"""Runs API routes."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core import CurrentAdmin, CurrentUser, DbSession
from app.models import Agent, AgentRun, AugmentedRun, Feedback, RunStatus, RunStep
from app.schemas import (
    AgentRunDetailResponse,
    AgentRunResponse,
    AugmentedRunResponse,
    RunListResponse,
    RunStepDetailResponse,
    RunStepResponse,
)
from app.services.augmentation import augment_run

router = APIRouter(prefix="/runs", tags=["runs"])


def _enrich_run_response(
    run: AgentRun, feedbacks: list[Feedback], steps_count: int
) -> dict:
    """Enrich run with computed fields."""
    run_feedbacks = [f for f in feedbacks if f.step_id is None]
    return {
        **{
            k: getattr(run, k)
            for k in AgentRunResponse.model_fields.keys()
            if hasattr(run, k)
        },
        "steps_count": steps_count,
        "feedback_count": len(run_feedbacks),
        "avg_score": (
            sum(f.score for f in run_feedbacks) / len(run_feedbacks)
            if run_feedbacks
            else None
        ),
    }


@router.get("/by-agent/{agent_id}", response_model=RunListResponse)
async def list_runs_for_agent(
    agent_id: int,
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0),
    status_filter: RunStatus | None = Query(default=None, alias="status"),
):
    """List runs for a specific agent."""
    # Verify agent exists
    agent_result = await db.execute(select(Agent).where(Agent.id == agent_id))
    if not agent_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
        )

    # Build query
    query = select(AgentRun).where(AgentRun.agent_id == agent_id)
    if status_filter:
        query = query.where(AgentRun.status == status_filter)
    query = query.order_by(AgentRun.created_at.desc()).offset(offset).limit(limit)

    # Get runs
    result = await db.execute(query)
    runs = result.scalars().all()

    # Get total count
    count_query = select(func.count(AgentRun.id)).where(AgentRun.agent_id == agent_id)
    if status_filter:
        count_query = count_query.where(AgentRun.status == status_filter)
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Enrich with feedback and steps count
    run_ids = [r.id for r in runs]
    if run_ids:
        # Get feedbacks
        fb_result = await db.execute(
            select(Feedback).where(Feedback.run_id.in_(run_ids))
        )
        all_feedbacks = fb_result.scalars().all()

        # Get steps counts
        steps_result = await db.execute(
            select(RunStep.run_id, func.count(RunStep.id))
            .where(RunStep.run_id.in_(run_ids))
            .group_by(RunStep.run_id)
        )
        steps_counts = {row[0]: row[1] for row in steps_result.all()}

        items = []
        for run in runs:
            run_feedbacks = [f for f in all_feedbacks if f.run_id == run.id]
            items.append(
                AgentRunResponse(
                    **_enrich_run_response(
                        run, run_feedbacks, steps_counts.get(run.id, 0)
                    )
                )
            )
    else:
        items = []

    return RunListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{run_id}", response_model=AgentRunDetailResponse)
async def get_run(
    run_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get a specific run with details."""
    result = await db.execute(
        select(AgentRun)
        .where(AgentRun.id == run_id)
        .options(
            selectinload(AgentRun.steps),
            selectinload(AgentRun.feedbacks).selectinload(Feedback.reviewer),
            selectinload(AgentRun.augmented_run),
        )
    )
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    # Build response
    run_feedbacks = [f for f in run.feedbacks if f.step_id is None]
    step_feedbacks = {s.id: [] for s in run.steps}
    for f in run.feedbacks:
        if f.step_id and f.step_id in step_feedbacks:
            step_feedbacks[f.step_id].append(f)

    steps_response = []
    for step in run.steps:
        sf = step_feedbacks.get(step.id, [])
        # Extract phase from step name (e.g., "research.search" -> "research")
        phase = step.name.split(".")[0] if "." in step.name else None
        # Compute duration in milliseconds
        duration_ms = None
        if step.started_at and step.finished_at:
            duration_ms = int(
                (step.finished_at - step.started_at).total_seconds() * 1000
            )
        steps_response.append(
            RunStepResponse(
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
                started_at=step.started_at,
                finished_at=step.finished_at,
                created_at=step.created_at,
                phase=phase,
                duration_ms=duration_ms,
                feedback_count=len(sf),
                avg_score=sum(f.score for f in sf) / len(sf) if sf else None,
            )
        )

    feedbacks_response = [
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
        for f in run_feedbacks
    ]

    augmented = None
    if run.augmented_run:
        augmented = AugmentedRunResponse(
            ontology=run.augmented_run.ontology,
            summaries=run.augmented_run.summaries,
            created_at=run.augmented_run.created_at,
        )

    return AgentRunDetailResponse(
        id=run.id,
        agent_id=run.agent_id,
        agent_schema_id=run.agent_schema_id,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        input_preview=run.input_preview,
        output_preview=run.output_preview,
        trace_id=run.trace_id,
        error=run.error,
        created_at=run.created_at,
        steps_count=len(run.steps),
        feedback_count=len(run_feedbacks),
        avg_score=(
            sum(f.score for f in run_feedbacks) / len(run_feedbacks)
            if run_feedbacks
            else None
        ),
        augmented=augmented,
        steps=steps_response,
        feedbacks=feedbacks_response,
    )


@router.get("/{run_id}/steps", response_model=list[RunStepResponse])
async def get_run_steps(
    run_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get all steps for a run."""
    # Verify run exists
    run_result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    if not run_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    result = await db.execute(
        select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.index)
    )
    steps = result.scalars().all()

    # Get feedbacks for steps
    step_ids = [s.id for s in steps]
    if step_ids:
        fb_result = await db.execute(
            select(Feedback).where(Feedback.step_id.in_(step_ids))
        )
        feedbacks = fb_result.scalars().all()
        step_feedbacks = {}
        for f in feedbacks:
            if f.step_id not in step_feedbacks:
                step_feedbacks[f.step_id] = []
            step_feedbacks[f.step_id].append(f)
    else:
        step_feedbacks = {}

    return [
        RunStepResponse(
            id=step.id,
            run_id=step.run_id,
            parent_step_id=step.parent_step_id,
            index=step.index,
            kind=step.kind,
            name=step.name,
            input_preview=step.input_preview,
            output_preview=step.output_preview,
            state_snapshot=step.state_snapshot,
            artifacts=step.artifacts,
            meta=step.meta,
            started_at=step.started_at,
            finished_at=step.finished_at,
            created_at=step.created_at,
            feedback_count=len(step_feedbacks.get(step.id, [])),
            avg_score=(
                sum(f.score for f in step_feedbacks.get(step.id, []))
                / len(step_feedbacks.get(step.id, []))
                if step_feedbacks.get(step.id)
                else None
            ),
        )
        for step in steps
    ]


@router.post("/{run_id}/augment", status_code=status.HTTP_202_ACCEPTED)
async def trigger_augmentation(
    run_id: UUID,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Trigger augmentation for a run (admin only)."""
    # Verify run exists
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Run not found"
        )

    # Run augmentation in background
    background_tasks.add_task(augment_run, run_id)

    return {"message": "Augmentation triggered", "run_id": str(run_id)}
