"""Agent Execution API routes.

This module provides endpoints for executing agents and monitoring their status.
"""

import hashlib
import json
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from sqlalchemy import select

from app.adapters.deep_research import (
    DeepResearchAdapter,
    run_deep_research,
)
from app.core import CurrentAdmin, CurrentUser, DbSession
from app.core.database import async_session_maker
from app.models import Agent, AgentRun, AgentSchema, RunStatus
from app.schemas import ExecuteRunRequest, ExecuteRunResponse
from app.services.augmentation import augment_run

router = APIRouter(prefix="/agents", tags=["execution"])


async def _get_or_create_agent_schema(
    db, agent_id: int, schema_dict: dict
) -> AgentSchema:
    """Get or create an agent schema based on the schema dict."""
    # Compute schema hash
    schema_str = json.dumps(schema_dict, sort_keys=True)
    schema_hash = hashlib.sha256(schema_str.encode()).hexdigest()[:16]

    # Check if schema exists
    result = await db.execute(
        select(AgentSchema)
        .where(AgentSchema.agent_id == agent_id)
        .where(AgentSchema.schema_hash == schema_hash)
    )
    agent_schema = result.scalar_one_or_none()

    if not agent_schema:
        # Get next version
        result = await db.execute(
            select(AgentSchema)
            .where(AgentSchema.agent_id == agent_id)
            .order_by(AgentSchema.version.desc())
            .limit(1)
        )
        latest = result.scalar_one_or_none()
        next_version = (latest.version + 1) if latest else 1

        agent_schema = AgentSchema(
            agent_id=agent_id,
            version=next_version,
            schema_hash=schema_hash,
            json_schema=schema_dict,
        )
        db.add(agent_schema)
        await db.flush()

    return agent_schema


async def _execute_agent_task(
    run_id: UUID,
    agent_name: str,
    query: str,
    config: dict | None,
) -> None:
    """Background task to execute an agent.

    This runs the agent and updates the run status upon completion or failure.
    """
    async with async_session_maker() as db:
        try:
            # Get the run
            result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
            run = result.scalar_one_or_none()
            if not run:
                return

            # Update status to running
            run.status = RunStatus.RUNNING
            run.started_at = datetime.utcnow()
            await db.commit()

            # Execute based on agent type
            if DeepResearchAdapter.matches_agent_name(agent_name):
                result_data = await run_deep_research(
                    query=query,
                    run_id=run_id,
                    db_session_factory=async_session_maker,
                    config=config,
                )
                output = result_data.get("result", "")
            else:
                # For other agents, use the demo implementation
                from demos.pydantic_deep_research_agent.agent import (
                    run_deep_research as demo_run,
                )

                output = await demo_run(query)
                result_data = {"result": output, "references": []}

            # Update run as succeeded
            run.status = RunStatus.SUCCEEDED
            run.finished_at = datetime.utcnow()
            run.output_preview = output[:2000] if output else None
            await db.commit()

            # Run augmentation
            try:
                await augment_run(run_id)
            except Exception as e:
                # Augmentation failure shouldn't fail the run
                print(f"Augmentation failed for run {run_id}: {e}")

        except ValueError as e:
            # Handle missing API key or configuration errors
            async with async_session_maker() as db:
                result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
                run = result.scalar_one_or_none()
                if run:
                    run.status = RunStatus.FAILED
                    run.finished_at = datetime.utcnow()
                    run.error = str(e)
                    await db.commit()

        except Exception as e:
            # Handle any other errors
            async with async_session_maker() as db:
                result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
                run = result.scalar_one_or_none()
                if run:
                    run.status = RunStatus.FAILED
                    run.finished_at = datetime.utcnow()
                    run.error = f"Agent execution failed: {str(e)}"
                    await db.commit()


@router.post(
    "/{agent_id}/runs/execute",
    response_model=ExecuteRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def execute_agent_run(
    agent_id: int,
    request: ExecuteRunRequest,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentAdmin,
):
    """Execute an agent run (admin only).

    This endpoint creates a new run and starts the agent execution in the background.
    The run ID is returned immediately, and the status can be polled via GET /runs/{run_id}.

    Args:
        agent_id: The ID of the agent to execute
        request: The execution request containing the query and optional config

    Returns:
        ExecuteRunResponse with run_id and initial status

    Raises:
        404: Agent not found
        400: Invalid configuration
    """
    # Verify agent exists
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    # Get or create agent schema
    schema_dict = DeepResearchAdapter.STATE_SCHEMA
    agent_schema = await _get_or_create_agent_schema(db, agent_id, schema_dict)

    # Create the run
    run = AgentRun(
        agent_id=agent_id,
        agent_schema_id=agent_schema.id,
        status=RunStatus.QUEUED,
        input_preview=request.query[:1000] if request.query else None,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # Start background task
    # Merge model into config
    run_config = request.config or {}
    run_config["model"] = request.model

    background_tasks.add_task(
        _execute_agent_task,
        run_id=run.id,
        agent_name=agent.name,
        query=request.query,
        config=run_config,
    )

    return ExecuteRunResponse(
        run_id=run.id,
        status=run.status,
        message=f"Run queued for execution. Poll GET /runs/{run.id} for status updates.",
    )


@router.get("/{agent_id}/capabilities")
async def get_agent_capabilities(
    agent_id: int,
    db: DbSession,
    current_user: CurrentUser,
):
    """Get the capabilities of an agent.

    Returns information about what actions are available for this agent.
    """
    # Verify agent exists
    result = await db.execute(select(Agent).where(Agent.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found",
        )

    # Check if this agent supports execution
    can_execute = DeepResearchAdapter.matches_agent_name(agent.name)

    return {
        "agent_id": agent_id,
        "agent_name": agent.name,
        "can_execute": can_execute,
        "execution_endpoint": (
            f"/api/agents/{agent_id}/runs/execute" if can_execute else None
        ),
        "requires_openai_key": can_execute,
    }
