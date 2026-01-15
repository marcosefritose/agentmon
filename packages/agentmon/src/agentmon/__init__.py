"""AgentMon SDK - Decorator-based agent instrumentation."""

from agentmon.core import StepKind, get_current_run_id, log_step, step, trace_run
from agentmon.step_contract import (
    INPUT_PREVIEW_MAX_CHARS,
    OUTPUT_PREVIEW_MAX_CHARS,
    STANDARD_PHASES,
    ErrorType,
    StepError,
    StepMeta,
    StepStatus,
    get_phase_from_name,
    is_valid_step_name,
    truncate_preview,
    validate_step_kind,
    validate_step_name,
    validate_step_status,
)

__all__ = [
    # Core functions
    "trace_run",
    "log_step",
    "step",
    "get_current_run_id",
    # Enums
    "StepKind",
    "StepStatus",
    "ErrorType",
    # Data classes
    "StepError",
    "StepMeta",
    # Validation functions
    "is_valid_step_name",
    "validate_step_name",
    "validate_step_kind",
    "validate_step_status",
    "get_phase_from_name",
    "truncate_preview",
    # Constants
    "INPUT_PREVIEW_MAX_CHARS",
    "OUTPUT_PREVIEW_MAX_CHARS",
    "STANDARD_PHASES",
]

__version__ = "0.1.0"
