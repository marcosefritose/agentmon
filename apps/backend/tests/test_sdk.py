"""Tests for the AgentMon SDK core functionality."""

import pytest
from datetime import datetime
from uuid import UUID

from app.models import Agent, AgentRun, RunStep, RunStatus, StepKind


@pytest.mark.asyncio
async def test_create_agent(test_session):
    """Test creating an agent."""
    agent = Agent(
        name="test-agent",
        description="A test agent",
    )
    test_session.add(agent)
    await test_session.commit()
    await test_session.refresh(agent)

    assert agent.id is not None
    assert agent.name == "test-agent"
    assert agent.description == "A test agent"
    assert agent.created_at is not None


@pytest.mark.asyncio
async def test_create_run(test_session):
    """Test creating an agent run."""
    # Create agent first
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()
    await test_session.refresh(agent)

    # Create run
    run = AgentRun(
        agent_id=agent.id,
        status=RunStatus.RUNNING,
        started_at=datetime.utcnow(),
        input_preview="Test query",
    )
    test_session.add(run)
    await test_session.commit()
    await test_session.refresh(run)

    assert run.id is not None
    assert isinstance(run.id, UUID)
    assert run.status == RunStatus.RUNNING
    assert run.agent_id == agent.id


@pytest.mark.asyncio
async def test_run_status_transitions(test_session):
    """Test run status transitions."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(
        agent_id=agent.id,
        status=RunStatus.QUEUED,
    )
    test_session.add(run)
    await test_session.commit()

    # Transition to running
    run.status = RunStatus.RUNNING
    run.started_at = datetime.utcnow()
    await test_session.commit()
    assert run.status == RunStatus.RUNNING

    # Transition to succeeded
    run.status = RunStatus.SUCCEEDED
    run.finished_at = datetime.utcnow()
    await test_session.commit()
    assert run.status == RunStatus.SUCCEEDED


@pytest.mark.asyncio
async def test_log_step_increments_index(test_session):
    """Test that step indices are incremented correctly."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(
        agent_id=agent.id,
        status=RunStatus.RUNNING,
        started_at=datetime.utcnow(),
    )
    test_session.add(run)
    await test_session.commit()

    # Create multiple steps
    for i in range(5):
        step = RunStep(
            run_id=run.id,
            index=i,
            kind=StepKind.LLM_CALL,
            name=f"step_{i}",
            input_preview=f"input_{i}",
            output_preview=f"output_{i}",
        )
        test_session.add(step)

    await test_session.commit()

    # Query steps
    from sqlalchemy import select

    result = await test_session.execute(
        select(RunStep).where(RunStep.run_id == run.id).order_by(RunStep.index)
    )
    steps = result.scalars().all()

    assert len(steps) == 5
    for i, step in enumerate(steps):
        assert step.index == i
        assert step.name == f"step_{i}"


@pytest.mark.asyncio
async def test_step_kinds(test_session):
    """Test all step kinds."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(
        agent_id=agent.id,
        status=RunStatus.RUNNING,
    )
    test_session.add(run)
    await test_session.commit()

    # Create one step of each kind
    kinds = [
        StepKind.LLM_CALL,
        StepKind.TOOL_CALL,
        StepKind.STATE_UPDATE,
        StepKind.FINAL,
    ]
    for i, kind in enumerate(kinds):
        step = RunStep(
            run_id=run.id,
            index=i,
            kind=kind,
            name=f"step_{kind.value}",
        )
        test_session.add(step)

    await test_session.commit()

    from sqlalchemy import select

    result = await test_session.execute(select(RunStep).where(RunStep.run_id == run.id))
    steps = result.scalars().all()

    assert len(steps) == 4
    step_kinds = {s.kind for s in steps}
    assert step_kinds == set(kinds)


@pytest.mark.asyncio
async def test_step_state_snapshot(test_session):
    """Test storing state snapshots in steps."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(agent_id=agent.id, status=RunStatus.RUNNING)
    test_session.add(run)
    await test_session.commit()

    state = {
        "query": "test query",
        "sources": [{"url": "http://example.com", "title": "Test"}],
        "notes": ["note 1", "note 2"],
    }

    step = RunStep(
        run_id=run.id,
        index=0,
        kind=StepKind.STATE_UPDATE,
        name="state_update",
        state_snapshot=state,
    )
    test_session.add(step)
    await test_session.commit()
    await test_session.refresh(step)

    assert step.state_snapshot == state
    assert step.state_snapshot["query"] == "test query"
    assert len(step.state_snapshot["sources"]) == 1


@pytest.mark.asyncio
async def test_step_artifacts(test_session):
    """Test storing artifacts in steps."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(agent_id=agent.id, status=RunStatus.RUNNING)
    test_session.add(run)
    await test_session.commit()

    artifacts = {
        "sources": [
            {"url": "http://example1.com", "title": "Source 1"},
            {"url": "http://example2.com", "title": "Source 2"},
        ],
    }

    step = RunStep(
        run_id=run.id,
        index=0,
        kind=StepKind.TOOL_CALL,
        name="search",
        artifacts=artifacts,
    )
    test_session.add(step)
    await test_session.commit()
    await test_session.refresh(step)

    assert step.artifacts == artifacts
    assert len(step.artifacts["sources"]) == 2


@pytest.mark.asyncio
async def test_step_meta(test_session):
    """Test storing meta information in steps."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(agent_id=agent.id, status=RunStatus.RUNNING)
    test_session.add(run)
    await test_session.commit()

    meta = {
        "model": "gpt-4",
        "tokens": 500,
        "prompt_tokens": 100,
        "completion_tokens": 400,
        "cost": 0.02,
    }

    step = RunStep(
        run_id=run.id,
        index=0,
        kind=StepKind.LLM_CALL,
        name="synthesize",
        meta=meta,
    )
    test_session.add(step)
    await test_session.commit()
    await test_session.refresh(step)

    assert step.meta == meta
    assert step.meta["model"] == "gpt-4"
    assert step.meta["tokens"] == 500
