"""Step Contract Specification for AgentMon.

This module defines the canonical contract for RunSteps across all agents.
It ensures steps are consistent, comparable, and analyzable across runs.

Step Name Convention:
    <phase>.<action>[.<detail>]

Standard Phases (for research agents):
    - init: Initialization and setup
    - research: Information gathering (search, fetch)
    - extraction: Evidence and note extraction
    - synthesis: Answer generation and summarization
    - final: Final output

Examples:
    - init.state
    - research.search
    - research.fetch
    - research.parse
    - extraction.extract_notes
    - extraction.extract_claims
    - synthesis.outline
    - synthesis.compose
    - final.answer
"""

import enum
import os
import re
from dataclasses import dataclass, field
from typing import Any


class StepKind(str, enum.Enum):
    """Kind of step in an agent run."""

    LLM_CALL = "llm_call"
    TOOL_CALL = "tool_call"
    STATE_UPDATE = "state_update"
    FINAL = "final"


class StepStatus(str, enum.Enum):
    """Status of a step execution."""

    OK = "ok"
    ERROR = "error"
    SKIPPED = "skipped"


# Standard phases for agents
STANDARD_PHASES = frozenset(
    {
        "init",
        "research",
        "extraction",
        "synthesis",
        "final",
        "planning",
        "execution",
        "validation",
    }
)

# Step name pattern: <phase>.<action>[.<detail>]
# Phase: lowercase letters
# Action/Detail: lowercase letters, numbers, underscores
STEP_NAME_PATTERN = re.compile(r"^[a-z]+(?:\.[a-z][a-z0-9_]*)+$")

# Preview truncation limits
INPUT_PREVIEW_MAX_CHARS = 1000
OUTPUT_PREVIEW_MAX_CHARS = 2000


# Error types for structured error reporting
class ErrorType(str, enum.Enum):
    """Standard error types for steps."""

    TOOL_ERROR = "tool_error"
    LLM_ERROR = "llm_error"
    VALIDATION_ERROR = "validation_error"
    TIMEOUT_ERROR = "timeout_error"
    NETWORK_ERROR = "network_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    UNKNOWN_ERROR = "unknown_error"


@dataclass
class StepError:
    """Structured error information for a step."""

    type: str  # ErrorType value or custom type
    message: str
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "type": self.type,
            "message": self.message,
        }
        if self.details:
            result["details"] = self.details
        return result

    @classmethod
    def from_exception(
        cls, exc: Exception, error_type: str = ErrorType.UNKNOWN_ERROR
    ) -> "StepError":
        """Create a StepError from an exception."""
        return cls(
            type=error_type,
            message=str(exc),
            details={"exception_type": type(exc).__name__},
        )


@dataclass
class StepMeta:
    """Standardized meta fields for steps.

    For LLM_CALL:
        - model: Model identifier (e.g., "gpt-4o-mini")
        - provider: Provider name (e.g., "openai", "anthropic")
        - tokens_input: Input token count
        - tokens_output: Output token count
        - tokens_total: Total token count
        - cost_usd: Cost in USD
        - temperature: Temperature setting

    For TOOL_CALL:
        - tool_name: Tool identifier
        - tool_provider: Tool provider (e.g., "duckduckgo", "brave")
        - http_status_code: HTTP status code if applicable
        - http_url: URL if applicable
        - bytes: Response size in bytes

    For all steps:
        - duration_ms: Duration in milliseconds
        - attempt: Attempt number (for retries)
    """

    # Common fields
    duration_ms: int | None = None
    attempt: int | None = None

    # LLM-specific fields
    model: str | None = None
    provider: str | None = None
    tokens_input: int | None = None
    tokens_output: int | None = None
    tokens_total: int | None = None
    cost_usd: float | None = None
    temperature: float | None = None

    # Tool-specific fields
    tool_name: str | None = None
    tool_provider: str | None = None
    http_status_code: int | None = None
    http_url: str | None = None
    bytes: int | None = None

    # Additional custom fields
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to nested dictionary for JSON serialization.

        Structure:
            {
                "model": "...",
                "provider": "...",
                "tokens": {"input": ..., "output": ..., "total": ...},
                "cost": {"usd": ...},
                "tool": {"name": "...", "provider": "..."},
                "http": {"status_code": ..., "url": "..."},
                "duration_ms": ...,
                "attempt": ...,
                "bytes": ...,
                ...extra
            }
        """
        result: dict[str, Any] = {}

        # Duration and attempt
        if self.duration_ms is not None:
            result["duration_ms"] = self.duration_ms
        if self.attempt is not None:
            result["attempt"] = self.attempt

        # LLM fields
        if self.model is not None:
            result["model"] = self.model
        if self.provider is not None:
            result["provider"] = self.provider
        if self.temperature is not None:
            result["temperature"] = self.temperature

        # Tokens (nested)
        tokens = {}
        if self.tokens_input is not None:
            tokens["input"] = self.tokens_input
        if self.tokens_output is not None:
            tokens["output"] = self.tokens_output
        if self.tokens_total is not None:
            tokens["total"] = self.tokens_total
        if tokens:
            result["tokens"] = tokens

        # Cost (nested)
        if self.cost_usd is not None:
            result["cost"] = {"usd": self.cost_usd}

        # Tool fields (nested)
        tool = {}
        if self.tool_name is not None:
            tool["name"] = self.tool_name
        if self.tool_provider is not None:
            tool["provider"] = self.tool_provider
        if tool:
            result["tool"] = tool

        # HTTP fields (nested)
        http = {}
        if self.http_status_code is not None:
            http["status_code"] = self.http_status_code
        if self.http_url is not None:
            http["url"] = self.http_url
        if http:
            result["http"] = http

        # Bytes
        if self.bytes is not None:
            result["bytes"] = self.bytes

        # Extra fields
        result.update(self.extra)

        return result


def is_valid_step_name(name: str) -> bool:
    """Check if a step name follows the canonical pattern.

    Valid patterns:
        <phase>.<action>
        <phase>.<action>.<detail>

    Examples:
        research.search -> True
        research.fetch.html -> True
        init.state -> True
        invalid -> False
        RESEARCH.SEARCH -> False
        research. -> False
    """
    if not name:
        return False
    return STEP_NAME_PATTERN.match(name) is not None


def get_phase_from_name(name: str) -> str | None:
    """Extract the phase prefix from a step name.

    Examples:
        research.search -> research
        extraction.extract_notes -> extraction
        init.state -> init
        invalid -> None
    """
    if not name or "." not in name:
        return None
    return name.split(".")[0]


def validate_step_name(name: str, strict: bool = True) -> str:
    """Validate and potentially normalize a step name.

    Args:
        name: The step name to validate
        strict: If True, raise ValueError on invalid names.
                If False, return a fallback name.

    Returns:
        The validated step name (or fallback if not strict)

    Raises:
        ValueError: If strict and name is invalid
    """
    if is_valid_step_name(name):
        return name

    if strict:
        raise ValueError(
            f"Invalid step name '{name}'. Must match pattern '<phase>.<action>[.<detail>]' "
            f"using lowercase letters, numbers, and underscores. "
            f"Examples: 'research.search', 'extraction.extract_notes'"
        )

    # Return fallback name
    return "unknown.step"


def validate_step_kind(kind: str | StepKind) -> StepKind:
    """Validate and convert a step kind.

    Args:
        kind: The step kind (string or enum)

    Returns:
        StepKind enum value

    Raises:
        ValueError: If kind is not valid
    """
    if isinstance(kind, StepKind):
        return kind

    try:
        return StepKind(kind)
    except ValueError:
        valid_kinds = ", ".join(k.value for k in StepKind)
        raise ValueError(f"Invalid step kind '{kind}'. Must be one of: {valid_kinds}")


def validate_step_status(status: str | StepStatus | None) -> StepStatus:
    """Validate and convert a step status.

    Args:
        status: The step status (string, enum, or None for default)

    Returns:
        StepStatus enum value (defaults to OK)

    Raises:
        ValueError: If status is not valid
    """
    if status is None:
        return StepStatus.OK

    if isinstance(status, StepStatus):
        return status

    try:
        return StepStatus(status)
    except ValueError:
        valid_statuses = ", ".join(s.value for s in StepStatus)
        raise ValueError(
            f"Invalid step status '{status}'. Must be one of: {valid_statuses}"
        )


def truncate_preview(text: str | None, max_length: int) -> str | None:
    """Truncate text for preview, adding ellipsis if needed.

    Args:
        text: Text to truncate
        max_length: Maximum length

    Returns:
        Truncated text or None
    """
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def is_strict_mode() -> bool:
    """Check if strict validation mode is enabled.

    Controlled by AGENTMON_STRICT_MODE environment variable.
    Defaults to True in development, False in production.
    """
    env_value = os.environ.get("AGENTMON_STRICT_MODE")
    if env_value is not None:
        return env_value.lower() in ("1", "true", "yes")

    # Default based on environment
    env = os.environ.get("ENVIRONMENT", "development")
    return env == "development"


# Mapping from old step names to canonical names (for migration)
LEGACY_NAME_MAPPING = {
    "initialize": "init.state",
    "search_web": "research.search",
    "web_search": "research.search",
    "fetch_url": "research.fetch",
    "extract_notes": "extraction.extract_notes",
    "synthesize_draft": "synthesis.compose",
    "finalize_answer": "synthesis.finalize",
    "final": "final.answer",
    "complete": "final.answer",
    "search_results": "research.state",
    "notes_collected": "extraction.state",
    "begin_research": "init.begin",
    "write_research_brief": "planning.brief",
    "supervisor_planning": "planning.supervisor",
    "write_final_report": "synthesis.report",
}


def normalize_legacy_name(name: str) -> str:
    """Normalize a legacy step name to canonical format.

    Args:
        name: Legacy step name

    Returns:
        Canonical step name if mapping exists, original otherwise
    """
    return LEGACY_NAME_MAPPING.get(name, name)
