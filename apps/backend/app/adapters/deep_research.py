"""Pydantic Deep Research Agent Adapter.

This adapter integrates the external pydantic_deep_research_agent with AgentMon's
step tracing system. It wraps the agent's execution and logs meaningful steps
to the AgentMon database.

Integration Strategy:
- We use the demos/pydantic_deep_research_agent integration which provides
  a AgentMon-compatible wrapper around the research workflow
- Steps are logged via the agentmon SDK (log_step)
- State snapshots capture the research progress

If the real pydantic_deep_research_agent package is available (via pip install
from the GitHub repo), we use that. Otherwise, we fall back to our demo implementation.

Search Providers:
- Brave Search API (recommended) - set BRAVE_API_KEY environment variable
- Mock search (fallback for testing/development)

Step Contract:
- All steps use canonical names from app.agent_steps.pydantic_deep_research_agent
- Names follow the pattern: <phase>.<action>[.<detail>]
- Examples: research.search, extraction.extract_notes, final.answer
"""

import os
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.adapters.search import search_web
from app.adapters.web_fetch import fetch_url_content
from app.models.run_step import StepStatus


# OpenRouter base URL for API compatibility
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def _get_llm_config() -> tuple[str, str] | None:
    """Get LLM API configuration (key and base_url).

    Checks for OPENROUTER_API_KEY first, then falls back to OPENAI_API_KEY.
    Returns tuple of (api_key, base_url) or None if no valid key found.
    """
    # Check for OpenRouter first
    openrouter_key = os.environ.get("OPENROUTER_API_KEY", "")
    if openrouter_key and not openrouter_key.startswith("sk-your-"):
        return (openrouter_key, OPENROUTER_BASE_URL)

    # Fall back to OpenAI
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    if openai_key and not openai_key.startswith("sk-your-"):
        base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        return (openai_key, base_url)

    return None


# Backward compatibility alias
def _check_openai_key() -> str | None:
    """Check if an LLM API key (OpenRouter or OpenAI) is available."""
    config = _get_llm_config()
    return config[0] if config else None


def _truncate(text: str | None, max_length: int = 2000) -> str | None:
    """Truncate text to max length."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def _serialize_state(state: Any) -> dict:
    """Serialize a state object to dict."""
    if state is None:
        return {}
    if isinstance(state, dict):
        return state
    if isinstance(state, BaseModel):
        return state.model_dump()
    if is_dataclass(state) and not isinstance(state, type):
        return asdict(state)
    return {"value": str(state)}


class DeepResearchAdapter:
    """Adapter for running the Pydantic Deep Research Agent with AgentMon tracing."""

    AGENT_NAME = "pydantic_deep_research_agent"
    AGENT_NAME_ALT = "pydantic-deep-research-agent"  # Alternative with hyphens

    @classmethod
    def matches_agent_name(cls, name: str) -> bool:
        """Check if the given name matches this adapter."""
        return name in (cls.AGENT_NAME, cls.AGENT_NAME_ALT)

    AGENT_DESCRIPTION = (
        "Deep research agent using Pydantic AI. Searches the web, synthesizes "
        "information from multiple sources, and produces comprehensive research reports."
    )

    # Schema for the agent state
    STATE_SCHEMA = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The research query"},
            "research_brief": {
                "type": "string",
                "description": "Prepared research brief",
            },
            "running_summary": {
                "type": "string",
                "description": "Accumulated research findings",
            },
            "references": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Source URLs",
            },
            "current_research_iterations": {
                "type": "integer",
                "description": "Current iteration count",
            },
            "max_research_iterations": {
                "type": "integer",
                "description": "Maximum iterations allowed",
            },
            "search_provider": {
                "type": "string",
                "enum": ["brave", "mock"],
                "description": (
                    "Search provider to use (brave for Brave Search API, "
                    "mock for testing)"
                ),
            },
            "num_search_results": {
                "type": "integer",
                "description": "Number of search results to fetch (default: 5)",
            },
        },
        "required": ["query"],
    }

    def __init__(self, db_session_factory):
        """Initialize the adapter.

        Args:
            db_session_factory: Async session factory for database access
        """
        self.db_session_factory = db_session_factory
        self._run_id: UUID | None = None
        self._step_index: int = 0
        self._step_start_time: datetime | None = None

    async def _log_step(
        self,
        db,
        kind: str,
        name: str,
        input_data: Any = None,
        output_data: Any = None,
        state_snapshot: dict | None = None,
        artifacts: dict | None = None,
        meta: dict | None = None,
        status: StepStatus = StepStatus.OK,
        error: dict | None = None,
        started_at: datetime | None = None,
    ) -> None:
        """Log a step to the database.

        Args:
            db: Database session
            kind: Step kind (llm_call, tool_call, state_update, final)
            name: Canonical step name in dot notation
            input_data: Input data for the step
            output_data: Output data from the step
            state_snapshot: State snapshot after the step
            artifacts: Artifacts produced by the step
            meta: Metadata (model, tokens, tool info, etc.)
            status: Step status (ok, error, skipped)
            error: Structured error information if status is error
            started_at: When the step started (defaults to now)
        """
        from app.models import RunStep
        from app.models.run_step import StepKind as ModelStepKind

        now = datetime.utcnow()
        start = started_at or self._step_start_time or now

        # Calculate duration
        duration_ms = int((now - start).total_seconds() * 1000)

        # Merge duration into meta
        if meta is None:
            meta = {}
        meta["duration_ms"] = duration_ms

        step = RunStep(
            run_id=self._run_id,
            index=self._step_index,
            kind=ModelStepKind(kind),
            name=name,
            status=status,
            error=error,
            started_at=start,
            finished_at=now,
            input_preview=_truncate(str(input_data)) if input_data else None,
            output_preview=_truncate(str(output_data)) if output_data else None,
            state_snapshot=state_snapshot,
            artifacts=artifacts,
            meta=meta,
        )
        db.add(step)
        await db.flush()
        self._step_index += 1
        self._step_start_time = None

    def _start_step(self) -> datetime:
        """Mark the start of a step and return the start time."""
        self._step_start_time = datetime.utcnow()
        return self._step_start_time

    async def run(
        self,
        query: str,
        run_id: UUID,
        config: dict | None = None,
    ) -> dict:
        """Execute the deep research agent.

        Args:
            query: The research query
            run_id: The AgentMon run ID
            config: Optional configuration (max_iterations, etc.)

        Returns:
            Dict with 'result' (final report) and 'references' (source URLs)

        Raises:
            ValueError: If OPENAI_API_KEY is not set
            RuntimeError: If agent execution fails
        """
        # Check for API key (OpenRouter or OpenAI)
        llm_config = _get_llm_config()
        if not llm_config:
            raise ValueError(
                "No LLM API key configured. Please set either OPENROUTER_API_KEY "
                "or OPENAI_API_KEY environment variable to run the research agent."
            )

        # Set environment variables for the agent to use
        api_key, base_url = llm_config
        os.environ["OPENAI_API_KEY"] = api_key
        os.environ["OPENAI_BASE_URL"] = base_url

        self._run_id = run_id
        self._step_index = 0
        config = config or {}
        max_iterations = config.get("max_iterations", 5)
        model = config.get("model", "openai/gpt-4o-mini")

        async with self.db_session_factory() as db:
            try:
                # Try to use the real pydantic_deep_research_agent
                return await self._run_real_agent(db, query, max_iterations, model)
            except ImportError:
                # Fall back to demo agent
                return await self._run_demo_agent(db, query, model, config)

    async def _run_real_agent(
        self, db, query: str, max_iterations: int, model: str
    ) -> dict:
        """Run the real pydantic_deep_research_agent."""
        from pydantic_graph import Graph, End

        # Import the agent components
        from deep_research_agent.nodes import (
            BeginResearch,
            FinalReport,
            Researcher,
            Supervisor,
            WriteResearchBrief,
        )
        from deep_research_agent.state import ResearchState

        # Initialize state
        state = ResearchState()
        state.max_research_iterations = max_iterations

        # Log initial state with canonical name
        await self._log_step(
            db,
            kind="state_update",
            name="init.state",
            input_data={"query": query, "max_iterations": max_iterations},
            state_snapshot=_serialize_state(state),
        )

        # Create and run the graph
        graph = Graph(
            nodes=(
                BeginResearch,
                WriteResearchBrief,
                Supervisor,
                Researcher,
                FinalReport,
            )
        )

        # Log start with canonical name
        self._start_step()
        await self._log_step(
            db,
            kind="tool_call",
            name="init.begin",
            input_data={"query": query},
            meta={"tool": {"name": "graph_init"}},
        )
        await db.commit()

        # Run the graph with step tracking
        async with graph.iter(
            BeginResearch(query=query),
            state=state,
        ) as run:
            node = run.next_node

            while not isinstance(node, End):
                current_node = node
                node_name = type(current_node).__name__
                self._start_step()

                # Log node entry with canonical names
                if node_name == "WriteResearchBrief":
                    await self._log_step(
                        db,
                        kind="llm_call",
                        name="planning.brief",
                        input_data={"original_prompt": state.original_prompt},
                        meta={"model": model},
                    )
                elif node_name == "Supervisor":
                    await self._log_step(
                        db,
                        kind="llm_call",
                        name="planning.supervisor",
                        input_data={
                            "iteration": state.current_research_iterations,
                            "has_results": bool(
                                getattr(current_node, "acquired_results", None)
                            ),
                        },
                        state_snapshot=_serialize_state(state),
                        meta={"model": model},
                    )
                elif node_name == "Researcher":
                    topics = getattr(current_node, "research_topics", [])
                    await self._log_step(
                        db,
                        kind="tool_call",
                        name="research.search",
                        input_data={
                            "topics": (
                                [t.research_topic for t in topics] if topics else []
                            )
                        },
                        meta={"tool": {"name": "web_search", "provider": "duckduckgo"}},
                    )
                elif node_name == "FinalReport":
                    await self._log_step(
                        db,
                        kind="llm_call",
                        name="synthesis.report",
                        input_data={"summary_length": len(state.running_summary)},
                        meta={"model": model},
                    )

                await db.commit()

                # Execute the node
                self._start_step()
                node = await run.next(current_node)

                # Map node to canonical state update name
                state_name_map = {
                    "beginresearch": "init.state",
                    "writeresearchbrief": "planning.state",
                    "supervisor": "planning.state",
                    "researcher": "research.state",
                    "finalreport": "synthesis.state",
                }
                state_step_name = state_name_map.get(
                    node_name.lower(), f"research.state"
                )

                # Log state update after node execution
                await self._log_step(
                    db,
                    kind="state_update",
                    name=state_step_name,
                    output_data={
                        "research_brief": _truncate(state.research_brief, 500),
                        "running_summary_length": len(state.running_summary),
                        "references_count": len(state.references),
                    },
                    state_snapshot=_serialize_state(state),
                )
                await db.commit()

            # Get final result
            result = run.result.output

        # Log final step with canonical name
        await self._log_step(
            db,
            kind="final",
            name="final.answer",
            input_data={"query": query},
            output_data=_truncate(result, 3000),
            state_snapshot=_serialize_state(state),
            artifacts={"references": state.references[:50]},  # Limit refs
        )
        await db.commit()

        return {
            "result": result,
            "references": state.references,
        }

    async def _run_demo_agent(
        self, db, query: str, model: str, config: dict | None = None
    ) -> dict:
        """Run the demo agent from demos/pydantic_deep_research_agent.

        Uses Brave Search API when available, falls back to mock search otherwise.
        """
        # Import the demo agent
        import sys

        sys.path.insert(0, "/app")
        sys.path.insert(0, "/app/packages/agentmon/src")

        from demos.pydantic_deep_research_agent.agent import (
            DeepResearchAgent,
            ResearchState,
            Source,
        )

        config = config or {}
        search_provider = config.get(
            "search_provider"
        )  # "brave", "mock", or None (auto)
        num_search_results = config.get("num_search_results", 5)

        agent = DeepResearchAgent(model=model)
        state = ResearchState(query=query)

        # Log initial state with canonical name
        self._start_step()
        await self._log_step(
            db,
            kind="state_update",
            name="init.state",
            input_data={"query": query},
            state_snapshot=state.model_dump(),
        )
        await db.commit()

        # Step 1: Search using configured provider (Brave or mock)
        self._start_step()
        search_results, search_meta = await search_web(
            query=query,
            num_results=num_search_results,
            provider=search_provider,
        )

        await self._log_step(
            db,
            kind="tool_call",
            name="research.search",
            input_data={"query": query, "num_results": num_search_results},
            output_data={"results_count": len(search_results)},
            meta={
                "tool": {
                    "name": "web_search",
                    "provider": search_meta.get("provider", "unknown"),
                },
                "http": {"status_code": 200} if search_results else {},
            },
        )
        await db.commit()

        # Convert search results to Source objects for the agent
        sources = [
            Source(url=r.url, title=r.title, snippet=r.snippet) for r in search_results
        ]
        state.sources = sources

        await self._log_step(
            db,
            kind="state_update",
            name="research.state",
            output_data={"sources_count": len(sources)},
            state_snapshot=state.model_dump(),
            artifacts={"sources": [s.model_dump() for s in sources]},
        )
        await db.commit()

        # Step 2 & 3: Fetch and extract for each source
        for source in sources:
            # Fetch real content from URL
            self._start_step()
            content, fetch_meta = await fetch_url_content(source.url)

            fetch_success = fetch_meta.get("success", False)
            fetch_status = StepStatus.OK if fetch_success else StepStatus.ERROR
            fetch_error = None
            if not fetch_success:
                fetch_error = {
                    "type": "tool_error",
                    "message": fetch_meta.get("error", "Failed to fetch URL"),
                    "details": {"url": source.url},
                }

            await self._log_step(
                db,
                kind="tool_call",
                name="research.fetch",
                input_data={"url": source.url},
                output_data={
                    "success": fetch_success,
                    "content_length": fetch_meta.get("content_length", 0),
                },
                meta={
                    "tool": {"name": "http_fetch"},
                    "http": {
                        "url": source.url,
                        "status_code": fetch_meta.get("status_code", 0),
                    },
                    "bytes": fetch_meta.get("content_length", 0),
                },
                status=fetch_status,
                error=fetch_error,
            )
            await db.commit()

            # Skip if fetch failed
            if not content or not fetch_success:
                state.notes.append(
                    f"[Failed to fetch content from {source.url}: "
                    f"{fetch_meta.get('error', 'Unknown error')}]"
                )
                continue

            self._start_step()
            try:
                notes, llm_meta = await agent.extract_notes(content, query)

                await self._log_step(
                    db,
                    kind="llm_call",
                    name="extraction.extract_notes",
                    input_data={"content_length": len(content), "query": query},
                    output_data=notes,
                    meta={
                        "model": llm_meta.get("model", model),
                        "tokens": llm_meta.get("tokens"),
                    },
                )
                await db.commit()
                state.notes.append(notes)
            except Exception as e:
                await self._log_step(
                    db,
                    kind="llm_call",
                    name="extraction.extract_notes",
                    input_data={"content_length": len(content), "query": query},
                    status=StepStatus.ERROR,
                    error={
                        "type": "llm_error",
                        "message": str(e),
                        "details": {"source_url": source.url},
                    },
                )
                await db.commit()
                # Continue with other sources

        await self._log_step(
            db,
            kind="state_update",
            name="extraction.state",
            output_data={"notes_count": len(state.notes)},
            state_snapshot=state.model_dump(),
        )
        await db.commit()

        # Step 4: Synthesize
        self._start_step()
        draft, meta = await agent.synthesize_draft(state.notes, query)
        state.draft_answer = draft

        await self._log_step(
            db,
            kind="llm_call",
            name="synthesis.compose",
            input_data={"notes_count": len(state.notes)},
            output_data=draft,
            meta={
                "model": meta.get("model", model),
                "tokens": meta.get("tokens"),
            },
        )
        await db.commit()

        # Step 5: Finalize
        self._start_step()
        final_answer, meta = await agent.finalize_answer(draft, query)
        state.final_answer = final_answer

        await self._log_step(
            db,
            kind="llm_call",
            name="synthesis.finalize",
            input_data={"draft_length": len(draft)},
            output_data=final_answer,
            meta={
                "model": meta.get("model", model),
                "tokens": meta.get("tokens"),
            },
        )
        await db.commit()

        # Final step with canonical name
        await self._log_step(
            db,
            kind="final",
            name="final.answer",
            input_data={"query": query},
            output_data=final_answer,
            state_snapshot=state.model_dump(),
            artifacts={
                "sources": [s.model_dump() for s in state.sources],
                "notes_count": len(state.notes),
            },
        )
        await db.commit()

        return {
            "result": final_answer,
            "references": [s.url for s in state.sources],
        }


async def run_deep_research(
    query: str,
    run_id: UUID,
    db_session_factory,
    config: dict | None = None,
) -> dict:
    """Public API: Run the deep research agent.

    This is the main entry point for executing the pydantic_deep_research_agent
    with full AgentMon step tracing.

    Args:
        query: The research query
        run_id: The AgentMon run ID (already created)
        db_session_factory: Async session factory for database access
        config: Optional configuration dict

    Returns:
        Dict with 'result' and 'references'
    """
    adapter = DeepResearchAdapter(db_session_factory)
    return await adapter.run(query, run_id, config)
