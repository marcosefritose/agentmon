"""Step Registry for Pydantic Deep Research Agent.

This module defines all canonical step names for the deep research agent.
These steps should be used consistently across all runs to enable
meaningful comparison, analysis, and ontology mapping.

Phases:
    - init: Initialization and setup
    - planning: Research planning and supervision
    - research: Information gathering (search, fetch)
    - extraction: Evidence and note extraction
    - synthesis: Answer generation and summarization
    - final: Final output
"""

from app.agent_steps.registry import AgentStepRegistry, register_agent_steps

# Create the registry for the deep research agent
deep_research_registry = AgentStepRegistry("pydantic_deep_research_agent")

# ============================================================
# INIT Phase - Initialization
# ============================================================
deep_research_registry.register(
    name="init.state",
    kind="state_update",
    phase="init",
    display_name="Initialize State",
    description="Initialize the research state with query and configuration",
    expected_meta_keys=[],
)

deep_research_registry.register(
    name="init.begin",
    kind="tool_call",
    phase="init",
    display_name="Begin Research",
    description="Start the research process",
    expected_meta_keys=[],
)

# ============================================================
# PLANNING Phase - Research Planning
# ============================================================
deep_research_registry.register(
    name="planning.brief",
    kind="llm_call",
    phase="planning",
    display_name="Write Research Brief",
    description="Generate research brief and plan",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="planning.supervisor",
    kind="llm_call",
    phase="planning",
    display_name="Supervisor Planning",
    description="Supervisor decides next research actions",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="planning.state",
    kind="state_update",
    phase="planning",
    display_name="Planning State Update",
    description="State snapshot after planning phase",
)

# ============================================================
# RESEARCH Phase - Information Gathering
# ============================================================
deep_research_registry.register(
    name="research.search",
    kind="tool_call",
    phase="research",
    display_name="Web Search",
    description="Search the web for information",
    expected_meta_keys=["tool.name", "tool.provider", "http.status_code"],
)

deep_research_registry.register(
    name="research.fetch",
    kind="tool_call",
    phase="research",
    display_name="Fetch URL",
    description="Fetch content from a URL",
    expected_meta_keys=["tool.name", "http.url", "http.status_code", "bytes"],
)

deep_research_registry.register(
    name="research.parse",
    kind="tool_call",
    phase="research",
    display_name="Parse Content",
    description="Parse and extract text from fetched content",
    expected_meta_keys=["bytes"],
)

deep_research_registry.register(
    name="research.state",
    kind="state_update",
    phase="research",
    display_name="Research State Update",
    description="State snapshot after research phase",
)

# ============================================================
# EXTRACTION Phase - Note and Evidence Extraction
# ============================================================
deep_research_registry.register(
    name="extraction.extract_notes",
    kind="llm_call",
    phase="extraction",
    display_name="Extract Notes",
    description="Extract relevant notes from content",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="extraction.extract_claims",
    kind="llm_call",
    phase="extraction",
    display_name="Extract Claims",
    description="Extract factual claims from content",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="extraction.state",
    kind="state_update",
    phase="extraction",
    display_name="Extraction State Update",
    description="State snapshot after extraction phase",
)

# ============================================================
# SYNTHESIS Phase - Answer Generation
# ============================================================
deep_research_registry.register(
    name="synthesis.outline",
    kind="llm_call",
    phase="synthesis",
    display_name="Create Outline",
    description="Create outline for the final answer",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="synthesis.compose",
    kind="llm_call",
    phase="synthesis",
    display_name="Compose Draft",
    description="Compose draft answer from notes",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="synthesis.finalize",
    kind="llm_call",
    phase="synthesis",
    display_name="Finalize Answer",
    description="Finalize and polish the answer",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="synthesis.report",
    kind="llm_call",
    phase="synthesis",
    display_name="Write Final Report",
    description="Write the final research report",
    expected_meta_keys=["model", "tokens"],
)

deep_research_registry.register(
    name="synthesis.state",
    kind="state_update",
    phase="synthesis",
    display_name="Synthesis State Update",
    description="State snapshot after synthesis phase",
)

# ============================================================
# FINAL Phase - Final Output
# ============================================================
deep_research_registry.register(
    name="final.answer",
    kind="final",
    phase="final",
    display_name="Final Answer",
    description="The final research answer with references",
    expected_meta_keys=[],
)

# Register the registry globally
register_agent_steps("pydantic_deep_research_agent", deep_research_registry)
# Also register with hyphenated name for compatibility
register_agent_steps("pydantic-deep-research-agent", deep_research_registry)


# Export for convenience
STEPS = deep_research_registry.get_all_steps()
PHASES = deep_research_registry.get_all_phases()


def get_display_name(step_name: str) -> str:
    """Get the display name for a step."""
    return deep_research_registry.get_display_name(step_name)


def get_phase(step_name: str) -> str | None:
    """Get the phase for a step."""
    return deep_research_registry.get_phase(step_name)


def is_valid_step(step_name: str) -> bool:
    """Check if a step name is valid for this agent."""
    return deep_research_registry.is_valid_step(step_name)
