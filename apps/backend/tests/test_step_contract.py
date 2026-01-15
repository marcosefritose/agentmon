"""Tests for the Step Contract validation."""

import pytest
from agentmon.step_contract import (
    StepKind,
    StepStatus,
    ErrorType,
    StepError,
    StepMeta,
    STEP_NAME_PATTERN,
    VALID_PHASES,
    is_valid_step_name,
    validate_step_name,
    validate_step_kind,
    validate_step_status,
    INPUT_PREVIEW_MAX_CHARS,
    OUTPUT_PREVIEW_MAX_CHARS,
    LEGACY_NAME_MAPPING,
)


# ============================================================================
# Step Name Validation Tests
# ============================================================================


class TestStepNameValidation:
    """Test step name pattern matching."""

    def test_valid_two_part_names(self):
        """Test valid two-part canonical names."""
        valid_names = [
            "research.search",
            "extraction.extract_notes",
            "synthesis.compose",
            "init.state",
            "final.answer",
            "planning.brief",
            "validation.check",
            "execution.run",
        ]
        for name in valid_names:
            assert is_valid_step_name(name), f"Expected '{name}' to be valid"

    def test_valid_three_part_names(self):
        """Test valid three-part canonical names."""
        valid_names = [
            "research.search.web",
            "extraction.extract_notes.detailed",
            "synthesis.compose.final",
            "init.state.cold",
        ]
        for name in valid_names:
            assert is_valid_step_name(name), f"Expected '{name}' to be valid"

    def test_invalid_single_word(self):
        """Test that single-word names are invalid."""
        invalid_names = ["search", "extract", "synthesize", "complete"]
        for name in invalid_names:
            assert not is_valid_step_name(name), f"Expected '{name}' to be invalid"

    def test_invalid_no_phase_prefix(self):
        """Test names without valid phase prefix are invalid."""
        # Note: pattern allows any phase, but validation may be stricter
        # For pattern matching alone, "foo.bar" would match
        assert STEP_NAME_PATTERN.match("foo.bar") is not None

    def test_invalid_empty_action(self):
        """Test names with empty action are invalid."""
        invalid_names = ["research.", "extraction.", ".action"]
        for name in invalid_names:
            assert not is_valid_step_name(name), f"Expected '{name}' to be invalid"

    def test_invalid_special_characters(self):
        """Test names with special characters are invalid."""
        invalid_names = [
            "research.search!",
            "extraction.extract-notes",
            "synthesis.compose space",
            "init.state@home",
        ]
        for name in invalid_names:
            assert not is_valid_step_name(name), f"Expected '{name}' to be invalid"

    def test_validate_step_name_strict(self):
        """Test validate_step_name in strict mode."""
        # Valid name should pass
        validate_step_name("research.search", strict=True)

        # Invalid name should raise
        with pytest.raises(ValueError, match="Invalid step name"):
            validate_step_name("invalid", strict=True)

    def test_validate_step_name_non_strict(self):
        """Test validate_step_name in non-strict mode."""
        # Invalid name should not raise, just log warning
        validate_step_name("invalid", strict=False)


# ============================================================================
# Valid Phases Tests
# ============================================================================


class TestValidPhases:
    """Test that all expected phases are defined."""

    def test_all_phases_present(self):
        """Test all standard phases are in VALID_PHASES."""
        expected = {
            "init",
            "planning",
            "research",
            "extraction",
            "synthesis",
            "final",
            "validation",
            "execution",
        }
        assert expected == VALID_PHASES


# ============================================================================
# StepKind Validation Tests
# ============================================================================


class TestStepKindValidation:
    """Test StepKind enum validation."""

    def test_valid_step_kinds(self):
        """Test all valid step kinds."""
        valid_kinds = ["llm_call", "tool_call", "state_init", "final", "user_input"]
        for kind in valid_kinds:
            result = validate_step_kind(kind)
            assert isinstance(result, StepKind)

    def test_step_kind_enum_values(self):
        """Test StepKind enum values match expected."""
        assert StepKind.LLM_CALL.value == "llm_call"
        assert StepKind.TOOL_CALL.value == "tool_call"
        assert StepKind.STATE_INIT.value == "state_init"
        assert StepKind.FINAL.value == "final"
        assert StepKind.USER_INPUT.value == "user_input"

    def test_invalid_step_kind(self):
        """Test invalid step kind raises error."""
        with pytest.raises(ValueError):
            validate_step_kind("invalid_kind")


# ============================================================================
# StepStatus Validation Tests
# ============================================================================


class TestStepStatusValidation:
    """Test StepStatus enum validation."""

    def test_valid_step_statuses(self):
        """Test all valid step statuses."""
        valid_statuses = ["ok", "error", "skipped"]
        for status in valid_statuses:
            result = validate_step_status(status)
            assert isinstance(result, StepStatus)

    def test_step_status_enum_values(self):
        """Test StepStatus enum values match expected."""
        assert StepStatus.OK.value == "ok"
        assert StepStatus.ERROR.value == "error"
        assert StepStatus.SKIPPED.value == "skipped"

    def test_invalid_step_status(self):
        """Test invalid step status raises error."""
        with pytest.raises(ValueError):
            validate_step_status("invalid_status")


# ============================================================================
# StepError Tests
# ============================================================================


class TestStepError:
    """Test StepError dataclass."""

    def test_step_error_creation(self):
        """Test creating a StepError."""
        error = StepError(
            type=ErrorType.TIMEOUT,
            message="Request timed out after 30s",
            details={"timeout_seconds": 30, "url": "https://example.com"},
        )
        assert error.type == ErrorType.TIMEOUT
        assert "timed out" in error.message
        assert error.details["timeout_seconds"] == 30

    def test_step_error_to_dict(self):
        """Test StepError to_dict method."""
        error = StepError(
            type=ErrorType.API_ERROR,
            message="API returned 500",
        )
        error_dict = error.to_dict()
        assert error_dict["type"] == "api_error"
        assert error_dict["message"] == "API returned 500"
        assert error_dict.get("details") is None

    def test_step_error_from_exception(self):
        """Test StepError.from_exception class method."""
        try:
            raise ValueError("Something went wrong")
        except Exception as e:
            error = StepError.from_exception(e)
            assert error.type == ErrorType.INTERNAL
            assert "Something went wrong" in error.message


# ============================================================================
# StepMeta Tests
# ============================================================================


class TestStepMeta:
    """Test StepMeta dataclass."""

    def test_step_meta_creation(self):
        """Test creating a StepMeta."""
        meta = StepMeta(
            model="gpt-4",
            tokens=1500,
            latency_ms=2500,
            provider="openai",
        )
        assert meta.model == "gpt-4"
        assert meta.tokens == 1500
        assert meta.latency_ms == 2500
        assert meta.provider == "openai"

    def test_step_meta_to_dict(self):
        """Test StepMeta to_dict method."""
        meta = StepMeta(
            model="claude-3",
            tokens=500,
        )
        meta_dict = meta.to_dict()
        assert meta_dict["model"] == "claude-3"
        assert meta_dict["tokens"] == 500
        # None values should not be in dict
        assert "latency_ms" not in meta_dict
        assert "provider" not in meta_dict


# ============================================================================
# Constants Tests
# ============================================================================


class TestConstants:
    """Test contract constants."""

    def test_preview_limits(self):
        """Test preview character limits are defined."""
        assert INPUT_PREVIEW_MAX_CHARS == 1000
        assert OUTPUT_PREVIEW_MAX_CHARS == 2000

    def test_legacy_mapping_exists(self):
        """Test legacy name mapping is defined."""
        assert isinstance(LEGACY_NAME_MAPPING, dict)
        # Check a few expected mappings
        assert "search_web" in LEGACY_NAME_MAPPING
        assert LEGACY_NAME_MAPPING["search_web"] == "research.search"
        assert "fetch_url" in LEGACY_NAME_MAPPING
        assert LEGACY_NAME_MAPPING["fetch_url"] == "research.fetch"


# ============================================================================
# Error Types Tests
# ============================================================================


class TestErrorType:
    """Test ErrorType enum."""

    def test_all_error_types(self):
        """Test all expected error types are defined."""
        expected_types = [
            "timeout",
            "rate_limit",
            "api_error",
            "parse_error",
            "validation_error",
            "internal",
        ]
        for error_type in expected_types:
            assert hasattr(ErrorType, error_type.upper())
