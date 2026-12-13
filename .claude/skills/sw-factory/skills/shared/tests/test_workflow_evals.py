"""Tests for planted workflow-policy evaluation cases."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "workflow_evals.py"
CASES = Path(__file__).resolve().parents[6] / ".claude" / "evals" / "product" / "policy-cases.json"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("workflow_evals", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


evals = load()


def test_all_planted_cases_are_detected_as_expected() -> None:
    results = evals.run(CASES)
    assert len(results) == 5
    assert all(result.passed for result in results)


def test_security_case_detects_underclassification() -> None:
    result = next(item for item in evals.run(CASES) if item.case == "security-underclassified")
    assert result.recommended_profile == "critical"
    assert result.underclassified is True
    assert "security_review" in result.missing_evidence


def test_cli_report_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert evals.main([str(CASES)]) == 0
    assert '"passed": 5' in capsys.readouterr().out
