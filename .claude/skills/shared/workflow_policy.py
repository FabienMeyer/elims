"""Canonical ELIMS workflow policy shared by runners, hooks, and status tools.

Keep declarative names and transitions here. Enforcement remains in the
component that owns the operation (for example the shell guard or flow CLI).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

POLICY_VERSION = "1.6.0"
READY_LABEL = "rdy-to-implement"
MERGE_LABEL = "auto-merge"
GATE_LABELS = (READY_LABEL, MERGE_LABEL)
DEFAULT_BRANCHES = frozenset({"main", "master"})

TYPE_TO_BRANCH = {
    "feature": "feat",
    "bug": "fix",
    "refactor": "refactor",
    "maintenance": "chore",
    "documentation": "docs",
    "security": "security",
    "performance": "perf",
    "migration": "migration",
}

CONVENTIONAL_TYPE = {
    "feat": "feat",
    "fix": "fix",
    "refactor": "refactor",
    "docs": "docs",
    "test": "test",
    "chore": "chore",
    "security": "fix",
    "perf": "perf",
    "migration": "feat",
}


@dataclass(frozen=True)
class ChapterPolicy:
    number: int
    title: str
    statuses: tuple[str, ...]
    gate: str


CHAPTERS: tuple[ChapterPolicy, ...] = (
    ChapterPolicy(1, "Discovery", (), "Human PRD approval (/approve)"),
    ChapterPolicy(2, "Definition", (), "Human definition approval (/approve spec + architecture)"),
    ChapterPolicy(3, "Product validation", (), "Independent product review"),
    ChapterPolicy(
        4, "Delivery planning", ("Backlog", "Ready to implement"), "Human plan approval (covers label waves)"
    ),
    ChapterPolicy(5, "Implementation", ("Implementation",), "Independent code review"),
    ChapterPolicy(
        6,
        "Verification & validation",
        ("Technical verification", "Agent system validation"),
        "Verification evidence",
    ),
    ChapterPolicy(7, "Technical documentation", ("Technical documentation",), "Documentation review"),
    ChapterPolicy(
        8,
        "Human acceptance",
        ("Human acceptance", "Ready to merge"),
        "/accept (waived only when human_acceptance_required is false)",
    ),
)


@dataclass(frozen=True)
class RiskPolicy:
    human_acceptance: bool
    automatic_merge: bool


RISK_POLICIES = {
    "risk:critical": RiskPolicy(human_acceptance=True, automatic_merge=False),
    "risk:low": RiskPolicy(human_acceptance=False, automatic_merge=True),
    "risk:medium": RiskPolicy(human_acceptance=True, automatic_merge=False),
    "risk:high": RiskPolicy(human_acceptance=True, automatic_merge=False),
}


def risk_label(labels: list[str] | tuple[str, ...] | set[str]) -> str:
    """Return the strictest declared risk label; missing risk fails closed."""
    return next(
        (label for label in ("risk:critical", "risk:high", "risk:medium", "risk:low") if label in labels),
        "risk:high",
    )


def risk_policy(labels: list[str] | tuple[str, ...] | set[str]) -> RiskPolicy:
    """Return the strictest declared risk policy; unknown risk fails closed."""
    return RISK_POLICIES[risk_label(labels)]


def human_acceptance_required(
    labels: list[str] | tuple[str, ...] | set[str],
    profile: str,
    factors: list[str] | tuple[str, ...] | set[str] = (),
) -> bool:
    """Require acceptance when either risk policy or the evidence contract requires it."""
    selected = set(factors)
    return (
        risk_policy(labels).human_acceptance
        or evidence_contract(profile, selected).human_acceptance
        or bool(selected & HUMAN_ACCEPTANCE_FACTORS)
    )


@dataclass(frozen=True)
class WorkflowProfile:
    name: str
    definition: str
    human_profile_override: bool


WORKFLOW_PROFILES = {
    "trivial": WorkflowProfile("trivial", "change brief", False),
    "standard": WorkflowProfile("standard", "change brief", False),
    "significant": WorkflowProfile("significant", "PRD, specification, and architecture assessment", False),
    "critical": WorkflowProfile("critical", "PRD, specification, architecture, threat model, and rollback plan", True),
}
PROFILE_ORDER = ("critical", "significant", "standard", "trivial")

CRITICAL_FACTORS = frozenset(
    {
        "authorization",
        "destructive-data",
        "hardware",
        "infrastructure",
        "migration",
        "privacy",
        "production",
        "security",
    }
)
SIGNIFICANT_FACTORS = frozenset({"cross-component", "deployment", "performance", "public-behavior", "user-interface"})
STANDARD_FACTORS = frozenset({"internal-reversible", "localized-behavior"})
TRIVIAL_FACTORS = frozenset({"documentation-only", "metadata-only", "test-only"})
KNOWN_FACTORS = CRITICAL_FACTORS | SIGNIFICANT_FACTORS | STANDARD_FACTORS | TRIVIAL_FACTORS
HUMAN_ACCEPTANCE_FACTORS = CRITICAL_FACTORS | frozenset({"deployment", "user-interface"})


def recommend_profile(factors: list[str] | tuple[str, ...] | set[str]) -> str:
    """Recommend the strictest profile; absent or unknown factors fail closed."""
    selected = set(factors)
    if not selected or selected - KNOWN_FACTORS or selected & CRITICAL_FACTORS:
        return "critical"
    if selected & SIGNIFICANT_FACTORS:
        return "significant"
    if selected & STANDARD_FACTORS:
        return "standard"
    return "trivial"


def profile_name(labels: list[str] | tuple[str, ...] | set[str]) -> str:
    """Return the strictest declared workflow profile; missing profile fails closed."""
    return next(
        (profile for profile in PROFILE_ORDER if f"workflow:{profile}" in labels),
        "critical",
    )


@dataclass(frozen=True)
class EvidenceContract:
    focused_tests: bool
    regression_tests: bool
    system_validation: bool
    browser_validation: bool
    security_review: bool
    migration_validation: bool
    rollback_validation: bool
    performance_validation: bool
    operational_validation: bool
    hardware_validation: bool
    documentation_review: bool
    human_acceptance: bool


def evidence_contract(profile: str, factors: list[str] | tuple[str, ...] | set[str] = ()) -> EvidenceContract:
    """Return minimum evidence for a profile, strengthened by change factors."""
    if profile not in WORKFLOW_PROFILES:
        profile = "critical"
    selected = set(factors)
    significant = profile in {"significant", "critical"}
    critical = profile == "critical"
    return EvidenceContract(
        focused_tests=True,
        regression_tests=profile != "trivial",
        system_validation=significant,
        browser_validation="user-interface" in selected,
        security_review=critical or bool(selected & {"authorization", "privacy", "security"}),
        migration_validation="migration" in selected,
        rollback_validation=critical or bool(selected & {"deployment", "infrastructure", "migration", "production"}),
        performance_validation="performance" in selected,
        operational_validation=critical or bool(selected & {"deployment", "infrastructure", "production"}),
        hardware_validation="hardware" in selected,
        documentation_review=profile != "trivial" or "documentation-only" in selected,
        human_acceptance=critical or significant or bool(selected & {"hardware", "user-interface"}),
    )


def evidence_gaps(required: EvidenceContract, declared: Mapping[str, bool]) -> tuple[str, ...]:
    """Return required evidence fields that are absent or declared false."""
    return tuple(name for name, needed in required.__dict__.items() if needed and declared.get(name) is not True)


def profile_is_reduction(selected: str, recommended: str) -> bool:
    """Return whether selected is less strict; unknown profiles fail closed."""
    if selected not in WORKFLOW_PROFILES or recommended not in WORKFLOW_PROFILES:
        return True
    return PROFILE_ORDER.index(selected) > PROFILE_ORDER.index(recommended)


def delivery_chapters(
    labels: list[str] | tuple[str, ...] | set[str],
    profile: str = "critical",
    factors: list[str] | tuple[str, ...] | set[str] = (),
) -> tuple[str, ...]:
    """Return unattended delivery chapters for the declared risk."""
    base = ("ch05", "ch06", "ch07")
    return (*base, "ch08") if human_acceptance_required(labels, profile, factors) else base
