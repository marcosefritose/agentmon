"""Augmentation service for post-run enrichment."""

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.agent_steps import get_registry
from app.core.config import settings
from app.core.database import async_session_maker
from app.models import AgentRun, AugmentedRun, RunStep, StepKind, StepStatus


# Ontology categories with metadata
# These are used when step registry is not available
ONTOLOGY_CATEGORIES = {
    "init": {
        "label": "Initialization",
        "description": "Setup and initialization",
        "order": 1,
    },
    "planning": {
        "label": "Planning",
        "description": "Research planning and supervision",
        "order": 2,
    },
    "research": {
        "label": "Research",
        "description": "Information gathering and search",
        "order": 3,
    },
    "extraction": {
        "label": "Extraction",
        "description": "Evidence and note extraction",
        "order": 4,
    },
    "synthesis": {
        "label": "Synthesis",
        "description": "Answer generation and summarization",
        "order": 5,
    },
    "final": {
        "label": "Final",
        "description": "Final output and results",
        "order": 6,
    },
    "validation": {
        "label": "Validation",
        "description": "Quality checks and validation",
        "order": 7,
    },
    "execution": {
        "label": "Execution",
        "description": "Task execution",
        "order": 8,
    },
    "unknown": {
        "label": "Other",
        "description": "Uncategorized steps",
        "order": 99,
    },
}


def get_phase_from_step_name(name: str) -> str:
    """Extract phase from canonical step name.

    Canonical names follow the pattern: <phase>.<action>[.<detail>]
    Examples:
        research.search -> research
        extraction.extract_notes -> extraction
        init.state -> init

    Falls back to 'unknown' for legacy/invalid names.
    """
    if not name or "." not in name:
        return "unknown"
    return name.split(".")[0]


def map_step_to_ontology(step: RunStep, agent_name: str | None = None) -> str:
    """Map a step to an ontology category.

    Uses a two-tier approach:
    1. First, try to get the phase from the step registry (if agent has one)
    2. Fall back to extracting phase from the canonical step name prefix

    Args:
        step: The step to categorize
        agent_name: Optional agent name to look up registry

    Returns:
        Category ID (phase name)
    """
    # Try registry first if agent name provided
    if agent_name:
        registry = get_registry(agent_name)
        if registry:
            phase = registry.get_phase(step.name)
            if phase:
                return phase

    # Fall back to prefix extraction from canonical name
    phase = get_phase_from_step_name(step.name)
    if phase in ONTOLOGY_CATEGORIES:
        return phase

    # Last resort: use kind-based defaults
    if step.kind == StepKind.FINAL:
        return "final"

    return "unknown"


def generate_step_summary(step: RunStep, max_length: int = 200) -> str:
    """Generate a heuristic summary for a step."""
    parts = []

    # Add kind info
    kind_labels = {
        StepKind.LLM_CALL: "LLM call",
        StepKind.TOOL_CALL: "Tool",
        StepKind.STATE_UPDATE: "State update",
        StepKind.FINAL: "Final output",
    }
    parts.append(f"{kind_labels.get(step.kind, 'Step')}: {step.name}")

    # Add status if not OK
    if hasattr(step, "status") and step.status != StepStatus.OK:
        parts.append(f"Status: {step.status.value}")

    # Add input preview
    if step.input_preview:
        input_text = step.input_preview[:100]
        if len(step.input_preview) > 100:
            input_text += "..."
        parts.append(f"Input: {input_text}")

    # Add output preview
    if step.output_preview:
        output_text = step.output_preview[:100]
        if len(step.output_preview) > 100:
            output_text += "..."
        parts.append(f"Output: {output_text}")

    # Add meta info
    if step.meta:
        if "model" in step.meta:
            parts.append(f"Model: {step.meta['model']}")
        if "tokens" in step.meta and isinstance(step.meta["tokens"], dict):
            total = step.meta["tokens"].get("total")
            if total:
                parts.append(f"Tokens: {total}")
        elif "tokens" in step.meta:
            parts.append(f"Tokens: {step.meta['tokens']}")
        if "duration_ms" in step.meta:
            parts.append(f"Duration: {step.meta['duration_ms']}ms")

    summary = " | ".join(parts)
    return summary[:max_length] if len(summary) > max_length else summary


def generate_run_summary(steps: list[RunStep], run: AgentRun) -> str:
    """Generate a heuristic summary for the entire run."""
    step_count = len(steps)
    llm_calls = sum(1 for s in steps if s.kind == StepKind.LLM_CALL)
    tool_calls = sum(1 for s in steps if s.kind == StepKind.TOOL_CALL)
    error_steps = sum(
        1 for s in steps if hasattr(s, "status") and s.status == StepStatus.ERROR
    )

    parts = [
        f"Run completed with status: {run.status.value}",
        f"Total steps: {step_count}",
        f"LLM calls: {llm_calls}",
        f"Tool calls: {tool_calls}",
    ]

    if error_steps > 0:
        parts.append(f"Errors: {error_steps}")

    if run.input_preview:
        parts.append(f"Query: {run.input_preview[:100]}")

    if run.output_preview:
        parts.append(f"Result: {run.output_preview[:150]}")

    if run.error:
        parts.append(f"Error: {run.error[:100]}")

    return " | ".join(parts)


def generate_step_normalized(step: RunStep) -> dict:
    """Generate a normalized representation of a step for analytics.

    Returns a dict with:
        - canonical_name: The step name
        - phase: The phase extracted from name
        - is_error: Whether the step had an error
        - tokens_total: Total tokens if available
        - duration_ms: Duration in ms if available
    """
    result = {
        "canonical_name": step.name,
        "phase": get_phase_from_step_name(step.name),
        "is_error": hasattr(step, "status") and step.status == StepStatus.ERROR,
    }

    if step.meta:
        # Extract tokens
        if "tokens" in step.meta:
            if isinstance(step.meta["tokens"], dict):
                result["tokens_total"] = step.meta["tokens"].get("total")
            else:
                result["tokens_total"] = step.meta["tokens"]

        # Extract duration
        if "duration_ms" in step.meta:
            result["duration_ms"] = step.meta["duration_ms"]

    return result


async def augment_run(run_id: UUID) -> None:
    """Augment a run with ontology mapping and summaries."""
    async with async_session_maker() as db:
        # Get run with steps and agent
        result = await db.execute(
            select(AgentRun)
            .where(AgentRun.id == run_id)
            .options(
                selectinload(AgentRun.steps),
                selectinload(AgentRun.agent),
            )
        )
        run = result.scalar_one_or_none()
        if not run:
            return

        steps = run.steps
        agent_name = run.agent.name if run.agent else None

        # Build ontology mapping using prefix-based approach
        ontology_groups: dict[str, list[str]] = {}
        step_normalized: dict[str, dict] = {}

        for step in steps:
            # Map to category using canonical name prefix
            category = map_step_to_ontology(step, agent_name)
            if category not in ontology_groups:
                ontology_groups[category] = []
            ontology_groups[category].append(str(step.id))

            # Generate normalized representation
            step_normalized[str(step.id)] = generate_step_normalized(step)

        # Sort groups by predefined order
        sorted_groups = sorted(
            ontology_groups.items(),
            key=lambda x: ONTOLOGY_CATEGORIES.get(x[0], {}).get("order", 50),
        )

        ontology = {
            "ontology_version": 2,  # Bumped version for new prefix-based approach
            "groups": [
                {
                    "id": cat_id,
                    "label": ONTOLOGY_CATEGORIES.get(cat_id, {}).get(
                        "label", cat_id.title()
                    ),
                    "description": ONTOLOGY_CATEGORIES.get(cat_id, {}).get(
                        "description", ""
                    ),
                    "step_ids": step_ids,
                }
                for cat_id, step_ids in sorted_groups
            ],
        }

        # Generate summaries
        step_summaries = {}
        for step in steps:
            # Only generate summaries for steps with long outputs
            if (
                step.output_preview
                and len(step.output_preview) > settings.summary_max_length
            ):
                step_summaries[str(step.id)] = generate_step_summary(step)

        run_summary = generate_run_summary(steps, run)

        summaries = {
            "step_summaries": step_summaries,
            "run_summary": run_summary,
            "step_normalized": step_normalized,  # Add normalized representations
        }

        # Check if augmented run exists
        existing = await db.execute(
            select(AugmentedRun).where(AugmentedRun.run_id == run_id)
        )
        aug_run = existing.scalar_one_or_none()

        if aug_run:
            aug_run.ontology = ontology
            aug_run.summaries = summaries
        else:
            aug_run = AugmentedRun(
                run_id=run_id,
                ontology=ontology,
                summaries=summaries,
            )
            db.add(aug_run)

        await db.commit()


def run_augmentation_sync(run_id: UUID) -> None:
    """Synchronous wrapper for augmentation (for use in non-async contexts)."""
    asyncio.run(augment_run(run_id))
