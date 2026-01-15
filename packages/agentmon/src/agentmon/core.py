"""Core AgentMon SDK functionality."""

import asyncio
import enum
import functools
import hashlib
import json
import logging
import uuid
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from datetime import datetime
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

from agentmon.step_contract import (
    INPUT_PREVIEW_MAX_CHARS,
    OUTPUT_PREVIEW_MAX_CHARS,
    ErrorType,
    StepError,
    StepMeta,
    StepStatus,
    is_strict_mode,
    is_valid_step_name,
    truncate_preview,
    validate_step_kind,
    validate_step_name,
    validate_step_status,
)

# Logger for SDK
logger = logging.getLogger("agentmon")

# Context variables for tracking current run
_current_run_id: ContextVar[uuid.UUID | None] = ContextVar(
    "current_run_id", default=None
)
_current_step_index: ContextVar[int] = ContextVar("current_step_index", default=0)
_db_session_factory: ContextVar[Any] = ContextVar("db_session_factory", default=None)


class StepKind(str, enum.Enum):
    """Kind of step in an agent run."""

    LLM_CALL = "llm_call"
    TOOL_CALL = "tool_call"
    STATE_UPDATE = "state_update"
    FINAL = "final"


def get_current_run_id() -> uuid.UUID | None:
    """Get the current run ID from context."""
    return _current_run_id.get()


def _get_next_step_index() -> int:
    """Get and increment the step index."""
    current = _current_step_index.get()
    _current_step_index.set(current + 1)
    return current


def _truncate(
    text: str | None, max_length: int = OUTPUT_PREVIEW_MAX_CHARS
) -> str | None:
    """Truncate text to max length."""
    return truncate_preview(text, max_length)


def _to_preview(data: Any, max_length: int = OUTPUT_PREVIEW_MAX_CHARS) -> str | None:
    """Convert data to a preview string."""
    if data is None:
        return None
    if isinstance(data, str):
        return _truncate(data, max_length)
    if isinstance(data, BaseModel):
        return _truncate(data.model_dump_json(), max_length)
    try:
        return _truncate(json.dumps(data, default=str), max_length)
    except Exception:
        return _truncate(str(data), max_length)


def _compute_schema_hash(schema: dict) -> str:
    """Compute a hash of the schema."""
    schema_str = json.dumps(schema, sort_keys=True)
    return hashlib.sha256(schema_str.encode()).hexdigest()[:16]


async def _get_or_create_agent(db, agent_name: str, description: str | None = None):
    """Get or create an agent by name."""
    from sqlalchemy import select

    # Import models dynamically to avoid circular imports
    try:
        from app.models import Agent
    except ImportError:
        # Fallback for when running outside the backend context
        return None

    result = await db.execute(select(Agent).where(Agent.name == agent_name))
    agent = result.scalar_one_or_none()

    if not agent:
        agent = Agent(name=agent_name, description=description)
        db.add(agent)
        await db.flush()

    return agent


async def _get_or_create_schema(db, agent_id: int, schema: dict):
    """Get or create an agent schema."""
    from sqlalchemy import select

    try:
        from app.models import AgentSchema
    except ImportError:
        return None

    schema_hash = _compute_schema_hash(schema)

    result = await db.execute(
        select(AgentSchema)
        .where(AgentSchema.agent_id == agent_id)
        .where(AgentSchema.schema_hash == schema_hash)
    )
    agent_schema = result.scalar_one_or_none()

    if not agent_schema:
        # Get latest version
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
            json_schema=schema,
        )
        db.add(agent_schema)
        await db.flush()

    return agent_schema


async def _create_run(
    db,
    agent_id: int,
    agent_schema_id: int | None,
    input_preview: str | None,
) -> uuid.UUID:
    """Create a new agent run."""
    try:
        from app.models import AgentRun, RunStatus
    except ImportError:
        # Return a fake UUID for testing
        return uuid.uuid4()

    run = AgentRun(
        agent_id=agent_id,
        agent_schema_id=agent_schema_id,
        status=RunStatus.RUNNING,
        started_at=datetime.utcnow(),
        input_preview=input_preview,
    )
    db.add(run)
    await db.flush()
    return run.id


async def _finish_run(
    db,
    run_id: uuid.UUID,
    success: bool,
    output_preview: str | None = None,
    error: str | None = None,
):
    """Mark a run as finished."""
    from sqlalchemy import select

    try:
        from app.models import AgentRun, RunStatus
    except ImportError:
        return

    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run:
        run.status = RunStatus.SUCCEEDED if success else RunStatus.FAILED
        run.finished_at = datetime.utcnow()
        run.output_preview = output_preview
        run.error = error


async def _log_step_async(
    db,
    run_id: uuid.UUID,
    kind: StepKind,
    name: str,
    input_data: Any = None,
    output_data: Any = None,
    state_snapshot: dict | None = None,
    artifacts: dict | None = None,
    meta: dict | None = None,
    raw: dict | None = None,
    parent_step_id: uuid.UUID | None = None,
    started_at: datetime | None = None,
    finished_at: datetime | None = None,
) -> uuid.UUID:
    """Log a step to the database."""
    try:
        from app.models import RunStep
        from app.models.run_step import StepKind as ModelStepKind
    except ImportError:
        return uuid.uuid4()

    index = _get_next_step_index()

    # Map SDK StepKind to model StepKind
    model_kind = ModelStepKind(kind.value)

    step = RunStep(
        run_id=run_id,
        parent_step_id=parent_step_id,
        index=index,
        kind=model_kind,
        name=name,
        started_at=started_at or datetime.utcnow(),
        finished_at=finished_at or datetime.utcnow(),
        input_preview=_to_preview(input_data),
        output_preview=_to_preview(output_data),
        state_snapshot=state_snapshot,
        artifacts=artifacts,
        meta=meta,
        raw=raw,
    )
    db.add(step)
    await db.flush()
    return step.id


def log_step(
    kind: StepKind | str,
    name: str,
    input_data: Any = None,
    output_data: Any = None,
    state_snapshot: dict | None = None,
    artifacts: dict | None = None,
    meta: dict | None = None,
    raw: dict | None = None,
    parent_step_id: uuid.UUID | None = None,
    status: StepStatus | str | None = None,
    error: StepError | dict | None = None,
) -> uuid.UUID | None:
    """
    Log a step in the current run.

    This is a synchronous wrapper that queues the step for async logging.
    In an async context, it schedules the logging as a task.

    Args:
        kind: Step kind (llm_call, tool_call, state_update, final)
        name: Canonical step name in dot notation (e.g., "research.search")
        input_data: Input data for the step
        output_data: Output data from the step
        state_snapshot: State snapshot after the step
        artifacts: Artifacts produced by the step
        meta: Metadata (model, tokens, tool info, etc.)
        raw: Raw data for debugging
        parent_step_id: Parent step ID for nested steps
        status: Step status (ok, error, skipped)
        error: Structured error information if status is error

    Returns:
        Step ID if logged, None otherwise

    Raises:
        ValueError: If name is invalid and strict mode is enabled
    """
    run_id = _current_run_id.get()
    if run_id is None:
        # Not in a traced run, silently skip
        return None

    db_factory = _db_session_factory.get()
    if db_factory is None:
        return None

    # Validate step name
    strict = is_strict_mode()
    try:
        validated_name = validate_step_name(name, strict=strict)
    except ValueError as e:
        if strict:
            raise
        logger.warning(f"Invalid step name '{name}': {e}")
        validated_name = "unknown.step"

    # Validate kind
    validated_kind = validate_step_kind(kind) if isinstance(kind, str) else kind

    # Validate status
    validated_status = validate_step_status(status)

    # Convert error to dict if needed
    error_dict = None
    if error is not None:
        if isinstance(error, StepError):
            error_dict = error.to_dict()
        elif isinstance(error, dict):
            error_dict = error
        else:
            error_dict = {"type": "unknown_error", "message": str(error)}

    # If error is set, status should be ERROR
    if error_dict and validated_status == StepStatus.OK:
        validated_status = StepStatus.ERROR

    # Store step data for batch commit
    step_data = {
        "run_id": run_id,
        "kind": validated_kind,
        "name": validated_name,
        "status": validated_status,
        "error": error_dict,
        "input_data": input_data,
        "output_data": output_data,
        "state_snapshot": state_snapshot,
        "artifacts": artifacts,
        "meta": meta,
        "raw": raw,
        "parent_step_id": parent_step_id,
        "index": _get_next_step_index(),
        "timestamp": datetime.utcnow(),
    }

    # Get the step queue from context
    step_queue = _step_queue.get()
    if step_queue is not None:
        step_queue.append(step_data)

    return None


# Step queue for batch commits
_step_queue: ContextVar[list | None] = ContextVar("step_queue", default=None)


@asynccontextmanager
async def step(
    kind: StepKind | str,
    name: str,
    input_data: Any = None,
    state_snapshot: dict | None = None,
    artifacts: dict | None = None,
    meta: dict | StepMeta | None = None,
    raw: dict | None = None,
    parent_step_id: uuid.UUID | None = None,
):
    """
    Context manager for logging a step with automatic status and error handling.

    Usage:
        async with step(StepKind.TOOL_CALL, "research.search", input_data=query) as s:
            result = await search(query)
            s.set_output(result)
            s.set_meta({"tool": {"name": "duckduckgo"}})

    The step will automatically:
        - Set status to OK if no exception is raised
        - Set status to ERROR and capture error details if an exception is raised
        - Log the step when exiting the context

    Args:
        kind: Step kind
        name: Canonical step name
        input_data: Input data for the step
        state_snapshot: Initial state snapshot
        artifacts: Artifacts produced by the step
        meta: Metadata (can be StepMeta or dict)
        raw: Raw data for debugging
        parent_step_id: Parent step ID for nested steps

    Yields:
        StepContext object with set_output, set_meta, set_error methods
    """

    class StepContext:
        def __init__(self):
            self.output_data: Any = None
            self.error: StepError | None = None
            self.status: StepStatus = StepStatus.OK
            self._meta = meta
            self._state_snapshot = state_snapshot
            self._artifacts = artifacts

        def set_output(self, data: Any) -> None:
            """Set the output data for this step."""
            self.output_data = data

        def set_meta(self, meta_update: dict | StepMeta) -> None:
            """Update the metadata for this step."""
            if isinstance(meta_update, StepMeta):
                meta_update = meta_update.to_dict()
            if self._meta is None:
                self._meta = meta_update
            elif isinstance(self._meta, StepMeta):
                self._meta = {**self._meta.to_dict(), **meta_update}
            else:
                self._meta = {**self._meta, **meta_update}

        def set_state(self, state: dict) -> None:
            """Update the state snapshot."""
            self._state_snapshot = state

        def set_artifacts(self, artifacts: dict) -> None:
            """Update the artifacts."""
            self._artifacts = artifacts

        def set_error(
            self, error_type: str, message: str, details: dict | None = None
        ) -> None:
            """Set an error for this step."""
            self.error = StepError(type=error_type, message=message, details=details)
            self.status = StepStatus.ERROR

        def skip(self, reason: str = "") -> None:
            """Mark this step as skipped."""
            self.status = StepStatus.SKIPPED
            if reason:
                self.output_data = reason

    ctx = StepContext()
    start_time = datetime.utcnow()

    try:
        yield ctx
    except Exception as e:
        # Capture exception as error
        error_type = ErrorType.UNKNOWN_ERROR
        if "timeout" in str(e).lower():
            error_type = ErrorType.TIMEOUT_ERROR
        elif "rate limit" in str(e).lower():
            error_type = ErrorType.RATE_LIMIT_ERROR
        elif "network" in str(e).lower() or "connection" in str(e).lower():
            error_type = ErrorType.NETWORK_ERROR

        ctx.error = StepError.from_exception(e, error_type)
        ctx.status = StepStatus.ERROR
        raise
    finally:
        # Calculate duration
        end_time = datetime.utcnow()
        duration_ms = int((end_time - start_time).total_seconds() * 1000)

        # Build final meta with duration
        final_meta = ctx._meta
        if isinstance(final_meta, StepMeta):
            final_meta.duration_ms = duration_ms
            final_meta = final_meta.to_dict()
        elif final_meta is None:
            final_meta = {"duration_ms": duration_ms}
        else:
            final_meta = {**final_meta, "duration_ms": duration_ms}

        # Log the step
        log_step(
            kind=kind,
            name=name,
            input_data=input_data,
            output_data=ctx.output_data,
            state_snapshot=ctx._state_snapshot,
            artifacts=ctx._artifacts,
            meta=final_meta,
            raw=raw,
            parent_step_id=parent_step_id,
            status=ctx.status,
            error=ctx.error,
        )


F = TypeVar("F", bound=Callable)


def trace_run(
    agent_name: str,
    schema: BaseModel | dict | None = None,
    description: str | None = None,
):
    """
    Decorator to trace an agent run.

    Usage:
        @trace_run(agent_name="my-agent", schema=MyStateSchema)
        async def run_agent(query: str) -> str:
            ...
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Get database session factory
            try:
                from app.core.database import async_session_maker
            except ImportError:
                # No database available, run without tracing
                return await func(*args, **kwargs)

            # Get schema dict
            if schema is None:
                schema_dict = {}
            elif isinstance(schema, type) and issubclass(schema, BaseModel):
                schema_dict = schema.model_json_schema()
            elif isinstance(schema, BaseModel):
                schema_dict = schema.model_json_schema()
            elif isinstance(schema, dict):
                schema_dict = schema
            else:
                schema_dict = {}

            # Prepare input preview
            input_preview = _to_preview({"args": args, "kwargs": kwargs})

            async with async_session_maker() as db:
                # Set context vars
                _db_session_factory.set(async_session_maker)
                _step_queue.set([])
                _current_step_index.set(0)

                try:
                    # Get or create agent
                    agent = await _get_or_create_agent(db, agent_name, description)
                    if agent is None:
                        return await func(*args, **kwargs)

                    # Get or create schema
                    agent_schema = await _get_or_create_schema(
                        db, agent.id, schema_dict
                    )

                    # Create run
                    run_id = await _create_run(
                        db,
                        agent.id,
                        agent_schema.id if agent_schema else None,
                        input_preview,
                    )
                    _current_run_id.set(run_id)

                    await db.commit()

                    # Execute the function
                    result = None
                    error = None
                    try:
                        result = await func(*args, **kwargs)
                    except Exception as e:
                        error = str(e)
                        raise
                    finally:
                        # Commit all queued steps
                        step_queue = _step_queue.get() or []
                        try:
                            from app.models import RunStep
                            from app.models.run_step import (
                                StepKind as ModelStepKind,
                                StepStatus as ModelStepStatus,
                            )

                            for step_data in step_queue:
                                # Convert status
                                model_status = ModelStepStatus.OK
                                if "status" in step_data and step_data["status"]:
                                    model_status = ModelStepStatus(
                                        step_data["status"].value
                                        if hasattr(step_data["status"], "value")
                                        else step_data["status"]
                                    )

                                step = RunStep(
                                    run_id=step_data["run_id"],
                                    parent_step_id=step_data["parent_step_id"],
                                    index=step_data["index"],
                                    kind=ModelStepKind(step_data["kind"].value),
                                    name=step_data["name"],
                                    status=model_status,
                                    error=step_data.get("error"),
                                    started_at=step_data["timestamp"],
                                    finished_at=datetime.utcnow(),
                                    input_preview=_to_preview(step_data["input_data"]),
                                    output_preview=_to_preview(
                                        step_data["output_data"]
                                    ),
                                    state_snapshot=step_data["state_snapshot"],
                                    artifacts=step_data["artifacts"],
                                    meta=step_data["meta"],
                                    raw=step_data["raw"],
                                )
                                db.add(step)
                        except ImportError:
                            pass

                        # Finish the run
                        await _finish_run(
                            db,
                            run_id,
                            success=(error is None),
                            output_preview=_to_preview(result),
                            error=error,
                        )
                        await db.commit()

                        # Run augmentation
                        if error is None:
                            try:
                                from app.services.augmentation import augment_run

                                await augment_run(run_id)
                            except Exception:
                                pass  # Augmentation failure shouldn't fail the run

                        # Reset context
                        _current_run_id.set(None)
                        _step_queue.set(None)

                    return result

                except Exception:
                    _current_run_id.set(None)
                    _step_queue.set(None)
                    raise

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync functions, run in async context
            return asyncio.run(async_wrapper(*args, **kwargs))

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
