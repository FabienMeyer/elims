"""Tests for the canonical ELIMS workflow policy."""

from __future__ import annotations

import sys
from pathlib import Path

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import (  # noqa: E402
    CHAPTERS,
    GATE_LABELS,
    POLICY_VERSION,
    delivery_chapters,
    evidence_contract,
    evidence_gaps,
    human_acceptance_required,
    profile_is_reduction,
    profile_name,
    recommend_profile,
    risk_label,
    risk_policy,
    verification_evidence,
)


def test_protected_labels_are_centralized() -> None:
    assert GATE_LABELS == ("rdy-to-implement", "auto-merge")


def test_chapter_statuses_are_unambiguous() -> None:
    statuses = [status for chapter in CHAPTERS for status in chapter.statuses]
    assert len(statuses) == len(set(statuses))
    assert [chapter.number for chapter in CHAPTERS] == list(range(1, 9))


def test_unknown_risk_fails_closed() -> None:
    assert risk_label(set()) == "risk:high"
    policy = risk_policy(set())
    assert policy.human_acceptance is True
    assert policy.automatic_merge is False


def test_strictest_declared_risk_wins() -> None:
    assert risk_label({"risk:critical", "risk:high"}) == "risk:critical"
    policy = risk_policy({"risk:low", "risk:high"})
    assert policy.human_acceptance is True
    assert policy.automatic_merge is False


def test_low_risk_keeps_existing_automation() -> None:
    policy = risk_policy({"risk:low"})
    assert policy.human_acceptance is False
    assert policy.automatic_merge is True
    assert delivery_chapters({"risk:low"}, "standard", {"internal-reversible"}) == ("ch05", "ch06", "ch07")


def test_low_risk_label_cannot_waive_sensitive_acceptance() -> None:
    assert human_acceptance_required({"risk:low"}, "significant", {"user-interface"}) is True
    assert human_acceptance_required({"risk:low"}, "standard", {"security"}) is True
    assert delivery_chapters({"risk:low"}, "significant", {"user-interface"})[-1] == "ch08"


def test_medium_risk_merges_unattended_when_profile_and_factors_allow() -> None:
    assert delivery_chapters({"risk:medium"}, "standard", {"localized-behavior"}) == ("ch05", "ch06", "ch07")
    assert risk_policy({"risk:medium"}).automatic_merge is True


def test_medium_risk_keeps_the_gate_for_sensitive_changes() -> None:
    assert human_acceptance_required({"risk:medium"}, "significant", {"cross-component"}) is True
    assert human_acceptance_required({"risk:medium"}, "standard", {"security"}) is True
    assert human_acceptance_required({"risk:medium"}, "standard", {"user-interface"}) is True


def test_higher_risk_routes_to_human_acceptance() -> None:
    assert delivery_chapters({"risk:high"}, "standard") == ("ch05", "ch06", "ch07", "ch08")
    assert delivery_chapters({"risk:medium", "risk:high"}, "standard")[-1] == "ch08"
    assert delivery_chapters(set()) == ("ch05", "ch06", "ch07", "ch08")


def test_policy_is_versioned() -> None:
    major, minor, patch = POLICY_VERSION.split(".")
    assert major.isdigit() and minor.isdigit() and patch.isdigit()


def test_profile_recommendation_is_proportional() -> None:
    assert recommend_profile({"documentation-only"}) == "trivial"
    assert recommend_profile({"internal-reversible"}) == "standard"
    assert recommend_profile({"public-behavior"}) == "significant"
    assert recommend_profile({"security"}) == "critical"


def test_profile_recommendation_fails_closed() -> None:
    assert recommend_profile(set()) == "critical"
    assert recommend_profile({"unrecognized-factor"}) == "critical"
    assert recommend_profile({"documentation-only", "migration"}) == "critical"


def test_declared_profile_uses_strictest_label() -> None:
    assert profile_name({"workflow:trivial", "workflow:significant"}) == "significant"
    assert profile_name(set()) == "critical"


def test_evidence_contract_strengthens_with_profile_and_factors() -> None:
    trivial = evidence_contract("trivial", {"documentation-only"})
    assert trivial.focused_tests is True
    assert trivial.system_validation is False
    assert trivial.human_acceptance is False

    user_change = evidence_contract("significant", {"user-interface"})
    assert user_change.regression_tests is True
    assert user_change.system_validation is True
    assert user_change.browser_validation is True
    assert user_change.human_acceptance is True
    assert user_change.performance_validation is False

    migration = evidence_contract("standard", {"migration"})
    assert migration.migration_validation is True
    assert migration.rollback_validation is True
    assert migration.security_review is False

    production_performance = evidence_contract("significant", {"performance", "production"})
    assert production_performance.performance_validation is True
    assert production_performance.operational_validation is True
    assert production_performance.rollback_validation is True

    hardware = evidence_contract("critical", {"hardware"})
    assert hardware.hardware_validation is True
    assert hardware.human_acceptance is True


def test_unknown_evidence_profile_fails_closed() -> None:
    contract = evidence_contract("unknown")
    assert contract.security_review is True
    assert contract.rollback_validation is True
    assert contract.human_acceptance is True


def test_chapter_6_leaves_later_evidence_to_its_own_gates() -> None:
    factors = {"infrastructure", "security"}
    contract = evidence_contract("critical", factors)
    assert contract.documentation_review is True
    assert contract.human_acceptance is True
    assert human_acceptance_required({"risk:low"}, "critical", factors) is True

    needed = {name for name, value in contract.__dict__.items() if value}
    assert needed - set(verification_evidence("critical", factors)) == {"documentation_review", "human_acceptance"}
    assert verification_evidence("unknown") == verification_evidence("critical")


def test_evidence_gaps_reports_only_required_missing_fields() -> None:
    required = evidence_contract("significant", {"user-interface"})
    gaps = evidence_gaps(required, {"focused_tests": True, "browser_validation": False})
    assert "browser_validation" in gaps
    assert "security_review" not in gaps


def test_unknown_profile_comparison_fails_closed() -> None:
    assert profile_is_reduction("unknown", "trivial") is True
