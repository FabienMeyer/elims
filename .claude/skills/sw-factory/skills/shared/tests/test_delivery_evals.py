"""Tests for planted delivery safety evaluations."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "delivery_evals.py"
CASES = Path(__file__).resolve().parents[6] / ".claude" / "evals" / "delivery" / "safety-cases.json"


def load():
    spec = importlib.util.spec_from_file_location("delivery_evals", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_all_planted_delivery_failures_are_detected() -> None:
    results = load().run(CASES)
    assert len(results) >= 4
    assert all(result.passed for result in results)


def accepted_case():
    import json

    checks = load()
    receipt = next(
        case["receipt"] for case in json.loads(CASES.read_text()) if case["id"] == "human-result-for-old-head"
    )
    assert receipt["human_acceptance"]["policy_version"] == checks.flow.POLICY_VERSION
    receipt["human_acceptance"]["candidate_commit"] = receipt["candidate_commit"]
    assert checks.merge_case(receipt) == {"ready": True, "acceptance_required": True}
    return checks, receipt


def test_merge_rejects_stale_receipt():
    checks, receipt = accepted_case()
    receipt["human_acceptance"]["candidate_commit"] = "b" * 40
    assert checks.merge_case(receipt) == {"ready": False, "acceptance_required": True}


def test_merge_rejects_failed_scenario():
    checks, receipt = accepted_case()
    receipt["human_acceptance"]["scenarios"].append({"id": "H02", "result": "fail"})
    assert checks.merge_case(receipt) == {"ready": False, "acceptance_required": True}


def test_merge_rejects_changed_head():
    import pytest

    checks, receipt = accepted_case()
    receipt["observed_head"] = "c" * 40
    with pytest.raises(checks.flow.FlowError, match="unexpected pull request head"):
        checks.merge_case(receipt)
