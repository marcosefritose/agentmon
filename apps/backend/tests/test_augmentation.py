"""Tests for the augmentation pipeline."""

import pytest
from datetime import datetime
from uuid import uuid4

from app.models import Agent, AgentRun, AugmentedRun, RunStep, RunStatus, StepKind
from app.services.augmentation import (
    generate_run_summary,
    generate_step_summary,
    map_step_to_ontology,
)


class MockStep:
    """Mock step for testing."""

    def __init__(
        self, name: str, kind: StepKind, output_preview: str = "", meta: dict = None
    ):
        self.id = uuid4()
        self.name = name
        self.kind = kind
        self.input_preview = "test input"
        self.output_preview = output_preview
        self.meta = meta or {}


class MockRun:
    """Mock run for testing."""

    def __init__(self, status: RunStatus = RunStatus.SUCCEEDED):
        self.id = uuid4()
        self.status = status
        self.input_preview = "test query"
        self.output_preview = "test result"
        self.error = None


def test_map_step_to_ontology_search():
    """Test ontology mapping for search-related steps."""
    step = MockStep("search_web", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "research"


def test_map_step_to_ontology_fetch():
    """Test ontology mapping for fetch steps."""
    step = MockStep("fetch_url", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "research"


def test_map_step_to_ontology_extract():
    """Test ontology mapping for extraction steps."""
    step = MockStep("extract_notes", StepKind.LLM_CALL)
    category = map_step_to_ontology(step)
    assert category == "extraction"


def test_map_step_to_ontology_synthesize():
    """Test ontology mapping for synthesis steps."""
    step = MockStep("synthesize_draft", StepKind.LLM_CALL)
    category = map_step_to_ontology(step)
    assert category == "synthesis"


def test_map_step_to_ontology_final():
    """Test ontology mapping for final steps."""
    step = MockStep("complete", StepKind.FINAL)
    category = map_step_to_ontology(step)
    assert category == "synthesis"


def test_map_step_to_ontology_default_tool():
    """Test default ontology mapping for tool calls."""
    step = MockStep("unknown_tool", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "research"


def test_generate_step_summary_basic():
    """Test basic step summary generation."""
    step = MockStep("search_web", StepKind.TOOL_CALL, output_preview="Found 3 results")
    summary = generate_step_summary(step)
    assert "Tool: search_web" in summary
    assert "Output:" in summary


def test_generate_step_summary_with_meta():
    """Test step summary with meta information."""
    step = MockStep(
        "synthesize",
        StepKind.LLM_CALL,
        output_preview="Generated answer",
        meta={"model": "gpt-4", "tokens": 500},
    )
    summary = generate_step_summary(step)
    assert "LLM call: synthesize" in summary
    assert "Model: gpt-4" in summary
    assert "Tokens: 500" in summary


def test_generate_step_summary_truncation():
    """Test step summary truncation for long outputs."""
    long_output = "x" * 500
    step = MockStep("step", StepKind.LLM_CALL, output_preview=long_output)
    summary = generate_step_summary(step, max_length=200)
    assert len(summary) <= 200


def test_generate_run_summary():
    """Test run summary generation."""
    steps = [
        MockStep("search", StepKind.TOOL_CALL),
        MockStep("fetch", StepKind.TOOL_CALL),
        MockStep("extract", StepKind.LLM_CALL),
        MockStep("synthesize", StepKind.LLM_CALL),
        MockStep("complete", StepKind.FINAL),
    ]
    run = MockRun()

    summary = generate_run_summary(steps, run)

    assert "succeeded" in summary.lower()
    assert "Total steps: 5" in summary
    assert "LLM calls: 2" in summary
    assert "Tool calls: 2" in summary


def test_generate_run_summary_with_error():
    """Test run summary with error."""
    steps = [MockStep("step", StepKind.TOOL_CALL)]
    run = MockRun(status=RunStatus.FAILED)
    run.error = "Something went wrong"

    summary = generate_run_summary(steps, run)

    assert "failed" in summary.lower()
    assert "Error:" in summary


@pytest.mark.asyncio
async def test_augmented_run_creation(test_session):
    """Test creating an augmented run."""
    agent = Agent(name="test-agent")
    test_session.add(agent)
    await test_session.commit()

    run = AgentRun(
        agent_id=agent.id,
        status=RunStatus.SUCCEEDED,
    )
    test_session.add(run)
    await test_session.commit()

    ontology = {
        "ontology_version": 1,
        "groups": [
            {"id": "research", "label": "Research", "step_ids": []},
        ],
    }
    summaries = {
        "step_summaries": {},
        "run_summary": "Test summary",
    }

    augmented = AugmentedRun(
        run_id=run.id,
        ontology=ontology,
        summaries=summaries,
    )
    test_session.add(augmented)
    await test_session.commit()
    await test_session.refresh(augmented)

    assert augmented.id is not None
    assert augmented.run_id == run.id
    assert augmented.ontology["ontology_version"] == 1
    assert augmented.summaries["run_summary"] == "Test summary"
