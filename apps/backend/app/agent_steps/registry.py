"""Step Registry Base.

Provides infrastructure for defining and validating agent-specific steps.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class StepDefinition:
    """Definition of a canonical step for an agent.

    Attributes:
        name: Canonical step name in dot notation (e.g., "research.search")
        kind: Step kind (llm_call, tool_call, state_update, final)
        phase: Phase this step belongs to (e.g., "research", "extraction")
        display_name: Human-readable name for UI display
        description: Description of what this step does
        expected_meta_keys: Expected meta keys for this step type
    """

    name: str
    kind: str
    phase: str
    display_name: str = ""
    description: str = ""
    expected_meta_keys: list[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.display_name:
            # Generate display name from step name
            # e.g., "research.search" -> "Research / Search"
            parts = self.name.split(".")
            self.display_name = " / ".join(p.replace("_", " ").title() for p in parts)


class AgentStepRegistry:
    """Registry of canonical steps for a specific agent.

    Usage:
        registry = AgentStepRegistry("my_agent")
        registry.register("research.search", kind="tool_call", phase="research")
        registry.register("extraction.notes", kind="llm_call", phase="extraction")

        # Validate a step
        if registry.is_valid_step("research.search"):
            ...

        # Get step info
        step_def = registry.get_step("research.search")
    """

    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self._steps: dict[str, StepDefinition] = {}
        self._phases: set[str] = set()

    def register(
        self,
        name: str,
        kind: str,
        phase: str,
        display_name: str = "",
        description: str = "",
        expected_meta_keys: list[str] | None = None,
    ) -> "AgentStepRegistry":
        """Register a step definition.

        Args:
            name: Canonical step name
            kind: Step kind (llm_call, tool_call, state_update, final)
            phase: Phase name
            display_name: Human-readable name
            description: Step description
            expected_meta_keys: Expected meta keys

        Returns:
            Self for chaining
        """
        step_def = StepDefinition(
            name=name,
            kind=kind,
            phase=phase,
            display_name=display_name,
            description=description,
            expected_meta_keys=expected_meta_keys or [],
        )
        self._steps[name] = step_def
        self._phases.add(phase)
        return self

    def is_valid_step(self, name: str) -> bool:
        """Check if a step name is valid for this agent."""
        return name in self._steps

    def get_step(self, name: str) -> StepDefinition | None:
        """Get step definition by name."""
        return self._steps.get(name)

    def get_phase(self, name: str) -> str | None:
        """Get the phase for a step name."""
        step_def = self._steps.get(name)
        if step_def:
            return step_def.phase
        # Fallback: extract from name prefix
        if "." in name:
            return name.split(".")[0]
        return None

    def get_display_name(self, name: str) -> str:
        """Get display name for a step."""
        step_def = self._steps.get(name)
        if step_def:
            return step_def.display_name
        # Fallback: generate from name
        parts = name.split(".")
        return " / ".join(p.replace("_", " ").title() for p in parts)

    def get_all_steps(self) -> dict[str, StepDefinition]:
        """Get all registered steps."""
        return dict(self._steps)

    def get_all_phases(self) -> set[str]:
        """Get all phases."""
        return set(self._phases)

    def get_steps_by_phase(self, phase: str) -> list[StepDefinition]:
        """Get all steps for a specific phase."""
        return [s for s in self._steps.values() if s.phase == phase]

    def validate_step(self, name: str, strict: bool = False) -> str:
        """Validate a step name and return it or raise/fallback.

        Args:
            name: Step name to validate
            strict: If True, raise ValueError for invalid steps

        Returns:
            The validated step name

        Raises:
            ValueError: If strict and step is not registered
        """
        if self.is_valid_step(name):
            return name

        if strict:
            valid_steps = ", ".join(sorted(self._steps.keys()))
            raise ValueError(
                f"Step '{name}' is not registered for agent '{self.agent_name}'. "
                f"Valid steps: {valid_steps}"
            )

        # In non-strict mode, allow the step but log warning
        return name

    def to_dict(self) -> dict[str, Any]:
        """Convert registry to dictionary for JSON serialization."""
        return {
            "agent_name": self.agent_name,
            "phases": sorted(self._phases),
            "steps": {
                name: {
                    "kind": step.kind,
                    "phase": step.phase,
                    "display_name": step.display_name,
                    "description": step.description,
                }
                for name, step in self._steps.items()
            },
        }


# Global registry storage
_registries: dict[str, AgentStepRegistry] = {}


def register_agent_steps(agent_name: str, registry: AgentStepRegistry) -> None:
    """Register a step registry for an agent."""
    _registries[agent_name] = registry


def get_registry(agent_name: str) -> AgentStepRegistry | None:
    """Get the step registry for an agent."""
    return _registries.get(agent_name)


def get_all_registries() -> dict[str, AgentStepRegistry]:
    """Get all registered step registries."""
    return dict(_registries)
