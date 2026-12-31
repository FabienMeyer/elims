"""Tests for risk-aware, exact-commit merge readiness."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "merge_readiness.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("isolated_merge_readiness", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


readiness = load()


def base() -> dict:
    return {
        "policy_version": readiness.POLICY_VERSION,
        "issue": 7,
        "candidate_commit": "abc",
        "observed_head": "abc",
        "risk": "low",
        "workflow_profile": "standard",
        "factors": ["internal-reversible"],
        "ci_conclusion": "success",
        "pull_request_draft": False,
        "project_status": "Ready to merge",
        "verification_confidence": "high",
        "verification_action": "pass",
        "documentation_action": "pass",
        "unresolved_blockers": [],
        "human_acceptance": None,
    }


def human_receipt(commit: str = "abc") -> dict:
    return {
        "policy_version": readiness.POLICY_VERSION,
        "source": "human-supplied",
        "issue": 7,
        "candidate_commit": commit,
        "executor": "release owner",
        "executed_at": "2026-12-04T12:00:00Z",
        "environment": "preview-7",
        "outcome": "human-accepted",
        "scenarios": [{"id": "H01", "result": "pass", "evidence": "video-1"}],
        "evidence": "acceptance/run-7",
    }


def test_low_standard_internal_change_can_waive_acceptance() -> None:
    result = readiness.assess(base())
    assert result.ready is True
    assert result.acceptance_required is False


def test_low_label_cannot_waive_sensitive_or_significant_change() -> None:
    value = base()
    value["factors"] = ["user-interface"]
    result = readiness.assess(value)
    assert result.acceptance_required is True
    assert result.ready is False
    value["human_acceptance"] = human_receipt()
    assert readiness.assess(value).ready is True


def test_human_acceptance_is_bound_to_exact_commit() -> None:
    value = base()
    value["risk"] = "high"
    value["human_acceptance"] = human_receipt("old")
    result = readiness.assess(value)
    assert result.ready is False
    assert any("exact candidate commit" in item for item in result.blockers)


def test_every_human_scenario_must_pass() -> None:
    value = base()
    value["risk"] = "high"
    value["human_acceptance"] = human_receipt()
    value["human_acceptance"]["scenarios"][0]["result"] = "blocked"
    assert readiness.assess(value).ready is False


def test_ci_head_evidence_and_project_gates_all_fail_closed() -> None:
    value = base()
    value["observed_head"] = "changed"
    value["ci_conclusion"] = "failure"
    value["verification_confidence"] = "medium"
    value["documentation_action"] = "block"
    value["project_status"] = "Human acceptance"
    result = readiness.assess(value)
    assert result.ready is False
    assert len(result.blockers) == 5


def test_migration_path_keeps_acceptance_despite_trivial_label():
    value = base()
    value.update(workflow_profile="trivial", factors=["documentation-only"], changed_paths=["backend/alembic/x.py"])
    result = readiness.assess(value)
    assert result.acceptance_required and not result.ready
