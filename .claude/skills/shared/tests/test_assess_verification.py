"""Tests for deterministic Chapter 6 evidence assessment."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import asdict
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "assess_verification.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("assess_verification", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


verification = load()


def receipt(profile: str = "trivial") -> dict:
    required = asdict(verification.evidence_contract(profile))
    evidence = {
        name: {"result": "pass", "anchor": "tree", "command": "pytest", "artifact": "report.txt"}
        for name, needed in required.items()
        if needed
    }
    return {
        "policy_version": verification.POLICY_VERSION,
        "workflow_profile": profile,
        "factors": [],
        "review_anchor": "tree",
        "actors": {
            "implementation": ["builder"],
            "technical_verifier": "verifier",
            "system_validator": "validator",
        },
        "evidence": evidence,
        "limitations": [],
    }


def test_complete_receipt_has_high_confidence() -> None:
    result = verification.assess(receipt())
    assert (result.confidence, result.action) == ("high", "pass")


def test_missing_required_evidence_blocks() -> None:
    value = receipt("significant")
    del value["evidence"]["system_validation"]
    result = verification.assess(value)
    assert (result.confidence, result.action) == ("low", "block")
    assert "system_validation: required evidence is missing" in result.blockers


def test_anchor_and_independence_fail_closed() -> None:
    value = receipt()
    value["actors"]["technical_verifier"] = "builder"
    value["evidence"]["focused_tests"]["anchor"] = "other"
    result = verification.assess(value)
    assert result.action == "block"
    assert any("independent" in item for item in result.blockers)
    assert any("anchor" in item for item in result.blockers)


def test_justified_not_applicable_and_limitations_escalate() -> None:
    value = receipt("significant")
    value["evidence"]["system_validation"] = {
        "result": "not-applicable",
        "anchor": "tree",
        "reason": "No runtime behavior exists in this leaf.",
    }
    value["limitations"] = ["Browser environment unavailable"]
    result = verification.assess(value)
    assert (result.confidence, result.action) == ("medium", "escalate")
    assert len(result.escalations) == 2


def test_bad_policy_and_failed_check_block() -> None:
    value = receipt()
    value["policy_version"] = "1.0.0"
    value["evidence"]["focused_tests"]["result"] = "fail"
    result = verification.assess(value)
    assert result.action == "block"
    assert len(result.blockers) == 2


def test_expected_profile_and_candidate_anchor_cannot_be_downgraded() -> None:
    value = receipt()
    result = verification.assess(
        value,
        expected_profile="critical",
        expected_anchor="other-tree",
        expected_factors=["user-interface"],
    )
    assert result.action == "block"
    assert len(result.blockers) == 3


def test_malformed_lists_are_rejected() -> None:
    value = receipt()
    value["limitations"] = "none"
    with pytest.raises(verification.VerificationReceiptError, match="limitations"):
        verification.assess(value)
    value = receipt()
    value["actors"]["implementation"] = "builder"
    with pytest.raises(verification.VerificationReceiptError, match="implementation"):
        verification.assess(value)
