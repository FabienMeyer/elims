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


def test_reduction_requires_complete_human_attribution(monkeypatch) -> None:
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "maintainer, owner")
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


@pytest.mark.parametrize(
    ("path", "factor", "profile"),
    [
        ("backend/alembic/versions/a.py", "migration", "critical"),
        ("backend/app/alembic/env.py", "migration", "critical"),
        (".claude/skills/a", "infrastructure", "critical"),
        (".github/workflows/a.yml", "infrastructure", "critical"),
        ("ruff.toml", "infrastructure", "critical"),
        ("frontend/src/view.ts", "user-interface", "significant"),
        ("backend/app/security.py", "security", "critical"),
        ("backend/app/authentication/login.py", "security", "critical"),
        ("backend/app/authorization.py", "security", "critical"),
    ],
)
def test_path_floor(path, factor, profile):
    result = assessment.assess_change(["documentation-only"], selected_profile="trivial", changed_paths=[path])
    assert set(result.factors) == {"documentation-only", factor}
    assert result.selected_profile == profile
    assert result.evidence["human_acceptance"]


def test_path_union_and_no_reduction():
    result = assessment.assess_change(
        ["security"], selected_profile="critical", changed_paths=["frontend/a", "frontend/a", "backend/alembic/x"]
    )
    assert result.factors == ("migration", "security", "user-interface")
    assert result.selected_profile == "critical"
    assert result.evidence["migration_validation"] and result.evidence["browser_validation"]


def test_similar_paths_do_not_match():
    result = assessment.assess_change(
        ["documentation-only"], changed_paths=["frontend-old/a", "backend/app/authors.py", "docs/frontend/x"]
    )
    assert result.selected_profile == "trivial"


@pytest.mark.parametrize(
    ("owners", "login"),
    [
        ("", "owner"),
        ("owner", "outsider"),
        ("owner", "owner,outsider"),
        ("github-actions", "GitHub-Actions"),
        ("factory[bot]", "factory[bot]"),
        ("owner, factory", "Factory"),
    ],
)
def test_override_rejects_unauthorized_attribution(owners, login, monkeypatch, capsys):
    monkeypatch.setenv("ELIMS_GATE_OWNERS", owners)
    monkeypatch.setenv("ELIMS_AUTOMATION_LOGIN", "factory")
    args = ["--factor", "security", "--profile", "significant", "--override-by", login, "--override-reason", "fixture"]
    assert assessment.main(args) == 2
    output = capsys.readouterr()
    assert "ELIMS_GATE_OWNERS" in output.err and not output.out


def test_reduction_requires_nonblank_reason(monkeypatch):
    monkeypatch.setenv("ELIMS_GATE_OWNERS", "owner")
    with pytest.raises(assessment.AssessmentError, match="--override-reason"):
        assessment.assess_change(
            {"security"}, selected_profile="significant", override_by="owner", override_reason="  "
        )
