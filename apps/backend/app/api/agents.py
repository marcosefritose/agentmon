"""Agents API routes."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core import CurrentAdmin, CurrentUser, DbSession
from app.models import Agent, AgentRun, Feedback, RunStep
from app.schemas import AgentCreate, AgentResponse, AgentUpdate
from app.schemas.analytics import AgentAnalytics

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("", response_model=list[AgentResponse])
async def list_agents(
    db: DbSession,
    current_user: CurrentUser,
):
    """List all agents."""
    result = await db.execute(select(Agent).order_by(Agent.name))
    agents = result.scalars().all()
    return agents


@router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(
    agent_data: AgentCreate,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Create a new agent (admin only)."""
    # Check if agent with name exists
    result = await db.execute(select(Agent).where(Agent.name == agent_data.name))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Agent with this name already exists",
        )

    agent = Agent(**agent_data.model_dump())
    db.add(agent)
    await db.commit()
    await db.refresh(agent)
    return agent


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: int,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get a specific agent."""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
        )
    return agent


@router.patch("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: int,
    agent_data: AgentUpdate,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Update an agent (admin only)."""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
        )

    update_data = agent_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(agent, key, value)

    await db.commit()
    await db.refresh(agent)
    return agent


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(
    agent_id: int,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Delete an agent (admin only)."""
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
        )

    await db.delete(agent)
    await db.commit()


@router.get("/{agent_id}/analytics", response_model=AgentAnalytics)
async def get_agent_analytics(
    agent_id: int,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Get analytics for an agent (admin only)."""
    # Get agent
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
        )

    # Get all runs for this agent
    runs_result = await db.execute(
        select(AgentRun).where(AgentRun.agent_id == agent_id)
    )
    runs = runs_result.scalars().all()
    runs_count = len(runs)

    if runs_count == 0:
        return AgentAnalytics(
            agent_id=agent_id,
            agent_name=agent.name,
            runs_count=0,
            success_rate=0.0,
            failure_rate=0.0,
            average_steps_per_run=0.0,
        )

    # Calculate success/failure rates
    succeeded = sum(1 for r in runs if r.status.value == "succeeded")
    failed = sum(1 for r in runs if r.status.value == "failed")
    success_rate = succeeded / runs_count if runs_count > 0 else 0.0
    failure_rate = failed / runs_count if runs_count > 0 else 0.0

    # Get run IDs
    run_ids = [r.id for r in runs]

    # Get all feedback for these runs
    feedback_result = await db.execute(
        select(Feedback).where(Feedback.run_id.in_(run_ids))
    )
    feedbacks = feedback_result.scalars().all()

    # Calculate average scores
    run_feedbacks = [f for f in feedbacks if f.step_id is None]
    step_feedbacks = [f for f in feedbacks if f.step_id is not None]

    avg_run_score = (
        sum(f.score for f in run_feedbacks) / len(run_feedbacks)
        if run_feedbacks
        else None
    )
    avg_step_score = (
        sum(f.score for f in step_feedbacks) / len(step_feedbacks)
        if step_feedbacks
        else None
    )

    # Score distribution
    score_distribution = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for f in feedbacks:
        score_distribution[f.score] = score_distribution.get(f.score, 0) + 1

    # Top labels
    label_counts: dict[str, int] = {}
    for f in feedbacks:
        if f.labels:
            for label in f.labels:
                label_counts[label] = label_counts.get(label, 0) + 1
    top_labels = sorted(label_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Average steps per run
    steps_result = await db.execute(select(RunStep).where(RunStep.run_id.in_(run_ids)))
    steps = steps_result.scalars().all()
    average_steps_per_run = len(steps) / runs_count if runs_count > 0 else 0.0

    # Common failure step kinds
    failed_runs = [r for r in runs if r.status.value == "failed"]
    failed_run_ids = [r.id for r in failed_runs]
    if failed_run_ids:
        failed_steps_result = await db.execute(
            select(RunStep).where(RunStep.run_id.in_(failed_run_ids))
        )
        failed_steps = failed_steps_result.scalars().all()
        kind_counts: dict[str, int] = {}
        for s in failed_steps:
            kind_counts[s.kind.value] = kind_counts.get(s.kind.value, 0) + 1
        common_failure_step_kinds = sorted(
            kind_counts.items(), key=lambda x: x[1], reverse=True
        )[:5]
    else:
        common_failure_step_kinds = []

    return AgentAnalytics(
        agent_id=agent_id,
        agent_name=agent.name,
        runs_count=runs_count,
        success_rate=success_rate,
        failure_rate=failure_rate,
        avg_run_score=avg_run_score,
        avg_step_score=avg_step_score,
        score_distribution=score_distribution,
        top_labels=top_labels,
        average_steps_per_run=average_steps_per_run,
        common_failure_step_kinds=common_failure_step_kinds,
    )
