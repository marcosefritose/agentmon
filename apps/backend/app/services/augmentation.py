"""Augmentation service for post-run enrichment."""

import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import async_session_maker
from app.models import AgentRun, AugmentedRun, RunStep, StepKind


# Ontology mapping rules - agent-agnostic base rules
ONTOLOGY_RULES = {
    "research": {
        "label": "Research",
        "description": "Information gathering and search",
        "name_patterns": [
            "search",
            "fetch",
            "read",
            "browse",
            "query",
            "web_search",
            "begin_research",
        ],
        "kinds": [StepKind.TOOL_CALL],
    },
    "extraction": {
        "label": "Extraction",
        "description": "Evidence and note extraction",
        "name_patterns": ["extract", "note", "evidence", "parse", "analyze", "notes"],
        "kinds": [StepKind.LLM_CALL, StepKind.STATE_UPDATE],
    },
    "synthesis": {
        "label": "Synthesis",
        "description": "Answer generation and summarization",
        "name_patterns": [
            "synthesize",
            "draft",
            "answer",
            "summarize",
            "conclude",
            "final",
            "complete",
            "report",
            "write_final",
        ],
        "kinds": [StepKind.LLM_CALL, StepKind.FINAL],
    },
    "planning": {
        "label": "Planning",
        "description": "Research planning and supervision",
        "name_patterns": [
            "supervisor",
            "plan",
            "brief",
            "write_research_brief",
            "supervisor_planning",
        ],
        "kinds": [StepKind.LLM_CALL],
    },
}


def map_step_to_ontology(step: RunStep) -> str | None:
    """Map a step to an ontology category based on rules."""
    step_name = step.name.lower()

    for category_id, rules in ONTOLOGY_RULES.items():
        # Check name patterns
        for pattern in rules["name_patterns"]:
            if pattern in step_name:
                return category_id

    # Default mapping by kind
    if step.kind == StepKind.TOOL_CALL:
        return "research"
    elif step.kind == StepKind.FINAL:
        return "synthesis"
    elif step.kind == StepKind.STATE_UPDATE:
        return "extraction"

    return None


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
        if "tokens" in step.meta:
            parts.append(f"Tokens: {step.meta['tokens']}")

    summary = " | ".join(parts)
    return summary[:max_length] if len(summary) > max_length else summary


def generate_run_summary(steps: list[RunStep], run: AgentRun) -> str:
    """Generate a heuristic summary for the entire run."""
    step_count = len(steps)
    llm_calls = sum(1 for s in steps if s.kind == StepKind.LLM_CALL)
    tool_calls = sum(1 for s in steps if s.kind == StepKind.TOOL_CALL)

    parts = [
        f"Run completed with status: {run.status.value}",
        f"Total steps: {step_count}",
        f"LLM calls: {llm_calls}",
        f"Tool calls: {tool_calls}",
    ]

    if run.input_preview:
        parts.append(f"Query: {run.input_preview[:100]}")

    if run.output_preview:
        parts.append(f"Result: {run.output_preview[:150]}")

    if run.error:
        parts.append(f"Error: {run.error[:100]}")

    return " | ".join(parts)


async def augment_run(run_id: UUID) -> None:
    """Augment a run with ontology mapping and summaries."""
    async with async_session_maker() as db:
        # Get run with steps
        result = await db.execute(
            select(AgentRun)
            .where(AgentRun.id == run_id)
            .options(selectinload(AgentRun.steps))
        )
        run = result.scalar_one_or_none()
        if not run:
            return

        steps = run.steps

        # Build ontology mapping
        ontology_groups: dict[str, list[str]] = {}
        for step in steps:
            category = map_step_to_ontology(step)
            if category:
                if category not in ontology_groups:
                    ontology_groups[category] = []
                ontology_groups[category].append(str(step.id))

        ontology = {
            "ontology_version": 1,
            "groups": [
                {
                    "id": cat_id,
                    "label": ONTOLOGY_RULES.get(cat_id, {}).get("label", cat_id),
                    "description": ONTOLOGY_RULES.get(cat_id, {}).get(
                        "description", ""
                    ),
                    "step_ids": step_ids,
                }
                for cat_id, step_ids in ontology_groups.items()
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
