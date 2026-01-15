"""Tests for the augmentation pipeline."""

import pytest
from datetime import datetime
from uuid import uuid4

from app.models import (
    Agent,
    AgentRun,
    AugmentedRun,
    RunStep,
    RunStatus,
    StepKind,
    StepStatus,
)
from app.services.augmentation import (
    generate_run_summary,
    generate_step_summary,
    map_step_to_ontology,
    get_phase_from_step_name,
    generate_step_normalized,
)


class MockStep:
    """Mock step for testing."""

    def __init__(
        self,
        name: str,
        kind: StepKind,
        output_preview: str = "",
        meta: dict = None,
        status: StepStatus = StepStatus.OK,
        error: dict = None,
    ):
        self.id = uuid4()
        self.name = name
        self.kind = kind
        self.input_preview = "test input"
        self.output_preview = output_preview
        self.meta = meta or {}
        self.status = status
        self.error = error


class MockRun:
    """Mock run for testing."""

    def __init__(self, status: RunStatus = RunStatus.SUCCEEDED):
        self.id = uuid4()
        self.status = status
        self.input_preview = "test query"
        self.output_preview = "test result"
        self.error = None


# ============================================================================
# Phase extraction tests
# ============================================================================


def test_get_phase_from_step_name_canonical():
    """Test phase extraction from canonical step names."""
    assert get_phase_from_step_name("research.search") == "research"
    assert get_phase_from_step_name("extraction.extract_notes") == "extraction"
    assert get_phase_from_step_name("synthesis.compose") == "synthesis"
    assert get_phase_from_step_name("init.state") == "init"
    assert get_phase_from_step_name("final.answer") == "final"


def test_get_phase_from_step_name_legacy():
    """Test phase extraction from legacy step names without dots."""
    # Legacy names should return the full name as phase
    assert get_phase_from_step_name("search_web") == "search_web"
    assert get_phase_from_step_name("complete") == "complete"


# ============================================================================
# Ontology mapping tests (prefix-based)
# ============================================================================


def test_map_step_to_ontology_research_prefix():
    """Test ontology mapping for research-prefixed steps."""
    step = MockStep("research.search", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "research"


def test_map_step_to_ontology_research_fetch():
    """Test ontology mapping for research.fetch steps."""
    step = MockStep("research.fetch", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "research"


def test_map_step_to_ontology_extraction_prefix():
    """Test ontology mapping for extraction-prefixed steps."""
    step = MockStep("extraction.extract_notes", StepKind.LLM_CALL)
    category = map_step_to_ontology(step)
    assert category == "extraction"


def test_map_step_to_ontology_synthesis_prefix():
    """Test ontology mapping for synthesis-prefixed steps."""
    step = MockStep("synthesis.compose", StepKind.LLM_CALL)
    category = map_step_to_ontology(step)
    assert category == "synthesis"


def test_map_step_to_ontology_final_prefix():
    """Test ontology mapping for final-prefixed steps."""
    step = MockStep("final.answer", StepKind.FINAL)
    category = map_step_to_ontology(step)
    assert category == "final"


def test_map_step_to_ontology_init_prefix():
    """Test ontology mapping for init-prefixed steps."""
    step = MockStep("init.state", StepKind.STATE_INIT)
    category = map_step_to_ontology(step)
    assert category == "init"


def test_map_step_to_ontology_planning_prefix():
    """Test ontology mapping for planning-prefixed steps."""
    step = MockStep("planning.brief", StepKind.LLM_CALL)
    category = map_step_to_ontology(step)
    assert category == "planning"


def test_map_step_to_ontology_unknown_prefix():
    """Test default ontology mapping for unknown prefix."""
    step = MockStep("unknown.action", StepKind.TOOL_CALL)
    category = map_step_to_ontology(step)
    assert category == "other"


# ============================================================================
# Step normalized tests
# ============================================================================


def test_generate_step_normalized_basic():
    """Test generating normalized step info."""
    steps = [
        MockStep("research.search", StepKind.TOOL_CALL),
        MockStep("research.fetch", StepKind.TOOL_CALL),
        MockStep("extraction.extract_notes", StepKind.LLM_CALL),
    ]

    normalized = generate_step_normalized(steps)

    assert "research.search" in normalized
    assert normalized["research.search"]["phase"] == "research"
    assert normalized["research.search"]["category"] == "research"
    assert normalized["research.search"]["count"] == 1


def test_generate_step_normalized_with_errors():
    """Test normalized step info includes error counts."""
    steps = [
        MockStep("research.search", StepKind.TOOL_CALL, status=StepStatus.OK),
        MockStep(
            "research.search",
            StepKind.TOOL_CALL,
            status=StepStatus.ERROR,
            error={"type": "timeout", "message": "Timeout"},
        ),
        MockStep("research.search", StepKind.TOOL_CALL, status=StepStatus.OK),
    ]

    normalized = generate_step_normalized(steps)

    assert normalized["research.search"]["count"] == 3
    assert normalized["research.search"]["error_count"] == 1


def test_generate_step_summary_basic():
    """Test basic step summary generation."""
    step = MockStep(
        "research.search", StepKind.TOOL_CALL, output_preview="Found 3 results"
    )
    summary = generate_step_summary(step)
    assert "Tool: research.search" in summary
    assert "Output:" in summary


def test_generate_step_summary_with_meta():
    """Test step summary with meta information."""
    step = MockStep(
        "synthesis.compose",
        StepKind.LLM_CALL,
        output_preview="Generated answer",
        meta={"model": "gpt-4", "tokens": 500},
    )
    summary = generate_step_summary(step)
    assert "LLM call: synthesis.compose" in summary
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
        MockStep("research.search", StepKind.TOOL_CALL),
        MockStep("research.fetch", StepKind.TOOL_CALL),
        MockStep("extraction.extract_notes", StepKind.LLM_CALL),
        MockStep("synthesis.compose", StepKind.LLM_CALL),
        MockStep("final.answer", StepKind.FINAL),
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
