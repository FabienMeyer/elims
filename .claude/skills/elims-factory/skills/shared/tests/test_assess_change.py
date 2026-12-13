"""Tests for deterministic Chapter 1 change assessment."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "assess_change.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("assess_change", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


assessment = load()


def test_uses_recommended_profile_by_default() -> None:
    result = assessment.assess_change({"public-behavior", "user-interface"})
    assert result.recommended_profile == "significant"
    assert result.selected_profile == "significant"
    assert result.override_required is False
    assert result.evidence["browser_validation"] is True


def test_escalation_needs_no_override() -> None:
    result = assessment.assess_change({"documentation-only"}, selected_profile="standard")
    assert result.recommended_profile == "trivial"
    assert result.selected_profile == "standard"


def test_reduction_requires_complete_human_attribution() -> None:
    with pytest.raises(assessment.AssessmentError, match="requires --override-by"):
        assessment.assess_change({"security"}, selected_profile="significant")
    result = assessment.assess_change(
        {"security"},
        selected_profile="significant",
        override_by="Owner",
        override_reason="Isolated non-production experiment",
    )
    assert result.override_required is True
    assert result.override_by == "Owner"


def test_override_is_rejected_without_reduction() -> None:
    with pytest.raises(assessment.AssessmentError, match="only when reducing"):
        assessment.assess_change(
            {"security"},
            override_by="Owner",
            override_reason="Not a reduction",
        )


def test_unknown_profile_is_rejected() -> None:
    with pytest.raises(assessment.AssessmentError, match="unknown workflow profile"):
        assessment.assess_change({"documentation-only"}, selected_profile="fast")


def test_cli_fails_closed_without_factors(capsys: pytest.CaptureFixture[str]) -> None:
    assert assessment.main([]) == 0
    output = capsys.readouterr().out
    assert '"recommended_profile": "critical"' in output


def test_cli_blocks_unattributed_reduction(capsys: pytest.CaptureFixture[str]) -> None:
    result = assessment.main(["--factor", "migration", "--profile", "standard"])
    assert result == 2
    assert "blocked:" in capsys.readouterr().err
