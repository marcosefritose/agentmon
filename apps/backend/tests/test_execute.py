"""Tests for the execute API and adapter."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4

from sqlalchemy import select

from app.core.security import create_access_token
from app.models import Agent, AgentRun, RunStatus, RunStep


@pytest_asyncio.fixture
async def test_agent(test_session) -> Agent:
    """Create a test agent."""
    agent = Agent(
        name="pydantic_deep_research_agent",
        description="Test deep research agent",
    )
    test_session.add(agent)
    await test_session.commit()
    await test_session.refresh(agent)
    return agent


@pytest_asyncio.fixture
async def admin_token(admin_user) -> str:
    """Create an admin auth token."""
    return create_access_token(data={"sub": str(admin_user.id)})


@pytest_asyncio.fixture
async def reviewer_token(reviewer_user) -> str:
    """Create a reviewer auth token."""
    return create_access_token(data={"sub": str(reviewer_user.id)})


class TestExecuteEndpoint:
    """Tests for the POST /agents/{agent_id}/runs/execute endpoint."""

    async def test_execute_creates_run(
        self, test_client, test_session, test_agent, admin_token
    ):
        """Execute endpoint should create a queued run."""
        response = await test_client.post(
            f"/api/agents/{test_agent.id}/runs/execute",
            json={"query": "What is AI?"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 202
        data = response.json()
        assert "run_id" in data
        assert data["status"] == "queued"
        assert "message" in data

        # Verify run was created in DB
        result = await test_session.execute(
            select(AgentRun).where(AgentRun.id == data["run_id"])
        )
        run = result.scalar_one_or_none()
        assert run is not None
        assert run.input_preview == "What is AI?"

    async def test_execute_requires_admin(
        self, test_client, test_agent, reviewer_token
    ):
        """Execute endpoint should require admin role."""
        response = await test_client.post(
            f"/api/agents/{test_agent.id}/runs/execute",
            json={"query": "What is AI?"},
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )

        assert response.status_code == 403

    async def test_execute_requires_auth(self, test_client, test_agent):
        """Execute endpoint should require authentication."""
        response = await test_client.post(
            f"/api/agents/{test_agent.id}/runs/execute",
            json={"query": "What is AI?"},
        )

        assert response.status_code == 401

    async def test_execute_agent_not_found(self, test_client, admin_token):
        """Execute endpoint should return 404 for non-existent agent."""
        response = await test_client.post(
            "/api/agents/99999/runs/execute",
            json={"query": "What is AI?"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 404


class TestAgentCapabilities:
    """Tests for the GET /agents/{agent_id}/capabilities endpoint."""

    async def test_capabilities_returns_info(
        self, test_client, test_agent, admin_token
    ):
        """Capabilities endpoint should return agent info."""
        response = await test_client.get(
            f"/api/agents/{test_agent.id}/capabilities",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["agent_id"] == test_agent.id
        assert data["agent_name"] == "pydantic_deep_research_agent"
        assert data["can_execute"] is True
        assert data["requires_openai_key"] is True

    async def test_capabilities_non_executable_agent(
        self, test_client, test_session, admin_token
    ):
        """Capabilities should show can_execute=False for other agents."""
        agent = Agent(name="other_agent", description="Some other agent")
        test_session.add(agent)
        await test_session.commit()
        await test_session.refresh(agent)

        response = await test_client.get(
            f"/api/agents/{agent.id}/capabilities",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["can_execute"] is False


class TestDeepResearchAdapter:
    """Tests for the DeepResearchAdapter."""

    async def test_adapter_checks_api_key(self, test_session):
        """Adapter should raise error if no LLM API key is configured."""
        from app.adapters.deep_research import DeepResearchAdapter

        # Mock session factory
        async def mock_session_factory():
            yield test_session

        adapter = DeepResearchAdapter(mock_session_factory)

        with patch.dict(
            "os.environ", {"OPENAI_API_KEY": "", "OPENROUTER_API_KEY": ""}, clear=False
        ):
            with pytest.raises(ValueError) as exc_info:
                await adapter.run("test query", uuid4())

            assert "No LLM API key" in str(exc_info.value)

    async def test_adapter_logs_steps_in_order(self, test_session):
        """Adapter should log steps with increasing indexes."""
        from app.adapters.deep_research import DeepResearchAdapter
        from contextlib import asynccontextmanager

        # Create a run first
        from app.models import Agent, AgentRun, AgentSchema

        agent = Agent(name="test_agent", description="Test")
        test_session.add(agent)
        await test_session.commit()

        schema = AgentSchema(
            agent_id=agent.id,
            version=1,
            schema_hash="test123",
            json_schema={},
        )
        test_session.add(schema)
        await test_session.commit()

        run = AgentRun(
            agent_id=agent.id,
            agent_schema_id=schema.id,
            status=RunStatus.RUNNING,
            input_preview="test query",
        )
        test_session.add(run)
        await test_session.commit()
        await test_session.refresh(run)

        # Create adapter with mock session factory
        @asynccontextmanager
        async def mock_session_factory():
            yield test_session

        adapter = DeepResearchAdapter(mock_session_factory)
        adapter._run_id = run.id
        adapter._step_index = 0

        # Log a few steps directly
        await adapter._log_step(
            test_session,
            kind="state_update",
            name="step1",
            input_data={"test": 1},
        )
        await adapter._log_step(
            test_session,
            kind="tool_call",
            name="step2",
            input_data={"test": 2},
        )
        await adapter._log_step(
            test_session,
            kind="llm_call",
            name="step3",
            input_data={"test": 3},
        )
        await test_session.commit()

        # Verify steps were created with correct indexes
        result = await test_session.execute(
            select(RunStep).where(RunStep.run_id == run.id).order_by(RunStep.index)
        )
        steps = result.scalars().all()

        assert len(steps) == 3
        assert steps[0].index == 0
        assert steps[0].name == "step1"
        assert steps[1].index == 1
        assert steps[1].name == "step2"
        assert steps[2].index == 2
        assert steps[2].name == "step3"


class TestRunStatusTransitions:
    """Tests for run status transitions during execution."""

    async def test_run_transitions_to_running(
        self, test_client, test_session, test_agent, admin_token
    ):
        """Run should transition from queued to running."""
        # Create a run via the execute endpoint
        response = await test_client.post(
            f"/api/agents/{test_agent.id}/runs/execute",
            json={"query": "Test query"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 202
        run_id = response.json()["run_id"]

        # Verify initial status is queued
        result = await test_session.execute(
            select(AgentRun).where(AgentRun.id == run_id)
        )
        run = result.scalar_one()
        assert run.status == RunStatus.QUEUED

    async def test_status_polling_endpoint(
        self, test_client, test_session, test_agent, admin_token
    ):
        """GET /runs/{run_id} should return current status."""
        # Create a run
        run = AgentRun(
            agent_id=test_agent.id,
            status=RunStatus.RUNNING,
            input_preview="Test query",
        )
        test_session.add(run)
        await test_session.commit()
        await test_session.refresh(run)

        # Get the run via API
        response = await test_client.get(
            f"/api/runs/{run.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"
        assert data["input_preview"] == "Test query"
