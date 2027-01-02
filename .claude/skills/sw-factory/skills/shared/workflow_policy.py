"""Canonical ELIMS workflow policy shared by runners, hooks, and status tools.

Keep declarative names and transitions here. Enforcement remains in the
component that owns the operation (for example the shell guard or flow CLI).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

POLICY_VERSION = "1.8.0"
READY_LABEL = "rdy-to-implement"
MERGE_LABEL = "auto-merge"
GATE_LABELS = (READY_LABEL, MERGE_LABEL)
DEFAULT_BRANCHES = frozenset({"main", "master"})

# Delivery modes of a published issue plan. In ``feature`` mode (the default)
# every leaf merges into one integration branch after CI and Chapters 5 to 7,
# and the human accepts the complete feature once, on the pull request from the
# integration branch to ``main``. In ``leaf`` mode each leaf merges to ``main``
# and keeps its own acceptance gate.
FEATURE_MODE = "feature"
LEAF_MODE = "leaf"
DELIVERY_MODES = (FEATURE_MODE, LEAF_MODE)
INTEGRATION_PREFIX = "integration"
# Leaves that may be in delivery at the same time (ELIMS_MAX_PARALLEL overrides).
DEFAULT_MAX_PARALLEL = 1
# Unattended retries of a delivery that stopped for a transient reason.
DEFAULT_TRANSIENT_RETRIES = 3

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
        4,
        "Delivery planning",
        ("Backlog", "Ready to implement"),
        "Independent issue review; the definition approval authorizes publication and every label wave",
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
        "/accept on the feature pull request (on the leaf in leaf mode); waived only when not required",
    ),
)


@dataclass(frozen=True)
class RiskPolicy:
    human_acceptance: bool
    automatic_merge: bool


RISK_POLICIES = {
    "risk:critical": RiskPolicy(human_acceptance=True, automatic_merge=False),
    "risk:low": RiskPolicy(human_acceptance=False, automatic_merge=True),
    # Medium risk merges unattended after CI and Chapter 6 high/pass and Chapter 7 pass evidence,
    # unless its profile (significant, critical) or a sensitive factor keeps the human gate.
    "risk:medium": RiskPolicy(human_acceptance=False, automatic_merge=True),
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


# Evidence that a later chapter produces and gates: the Chapter 7 receipt (assess_documentation.py)
# and the recorded human acceptance (flow.py accept). The Chapter 6 receipt cannot hold it, because
# neither exists yet and the Chapter 7 documentation changes the tree that Chapter 6 verified.
LATER_CHAPTER_EVIDENCE = frozenset({"documentation_review", "human_acceptance"})


def verification_evidence(profile: str, factors: list[str] | tuple[str, ...] | set[str] = ()) -> tuple[str, ...]:
    """Return the evidence that the Chapter 6 receipt must hold for a profile and its factors."""
    contract = evidence_contract(profile, factors)
    return tuple(name for name, needed in contract.__dict__.items() if needed and name not in LATER_CHAPTER_EVIDENCE)


def evidence_gaps(required: EvidenceContract, declared: Mapping[str, bool]) -> tuple[str, ...]:
    """Return required evidence fields that are absent or declared false."""
    return tuple(name for name, needed in required.__dict__.items() if needed and declared.get(name) is not True)


def profile_is_reduction(selected: str, recommended: str) -> bool:
    """Return whether selected is less strict; unknown profiles fail closed."""
    if selected not in WORKFLOW_PROFILES or recommended not in WORKFLOW_PROFILES:
        return True
    return PROFILE_ORDER.index(selected) > PROFILE_ORDER.index(recommended)


def delivery_mode(value: object) -> str:
    """Return the delivery mode of a plan; a missing value means feature mode, an unknown one fails."""
    mode = str(value or FEATURE_MODE)
    if mode not in DELIVERY_MODES:
        raise ValueError(f"unknown delivery_mode {mode!r}; use one of {', '.join(DELIVERY_MODES)}")
    return mode


def delivery_chapters(
    labels: list[str] | tuple[str, ...] | set[str],
    profile: str = "critical",
    factors: list[str] | tuple[str, ...] | set[str] = (),
    mode: str = LEAF_MODE,
) -> tuple[str, ...]:
    """Return unattended delivery chapters for one leaf.

    In feature mode Chapter 8 moves to the feature pull request, so a leaf ends
    after Chapter 7 and merges into the integration branch.
    """
    base = ("ch05", "ch06", "ch07")
    if mode == FEATURE_MODE:
        return base
    return (*base, "ch08") if human_acceptance_required(labels, profile, factors) else base


def feature_acceptance_required(
    package_profile: str,
    package_factors: list[str] | tuple[str, ...] | set[str],
    leaves: list[tuple[set[str], str, list[str]]],
) -> bool:
    """Return whether the feature pull request needs human acceptance.

    The package profile and factors keep the human gate even when every leaf
    has a lighter leaf-level profile. Each leaf is ``(labels, profile, factors)``.
    """
    selected = set(package_factors)
    if evidence_contract(package_profile, selected).human_acceptance or selected & HUMAN_ACCEPTANCE_FACTORS:
        return True
    return any(human_acceptance_required(labels, profile, factors) for labels, profile, factors in leaves)


# A profile grant and the protected-path exception are independent requirements.
PROTECTED_ROOTS = (".claude", ".github", ".githooks", "scripts", "tools", ".gitlab")
CHECKER_CONFIGS = frozenset(
    {
        "pyproject.toml",
        "pytest.ini",
        ".coveragerc",
        "ruff.toml",
        ".ruff.toml",
        "tox.ini",
        "conftest.py",
        ".pre-commit-config.yaml",
        "mypy.ini",
        "eslint.config.js",
        "eslint.config.mjs",
        "vitest.config.ts",
        "playwright.config.ts",
        "mkdocs.yml",
        "mkdocs.yaml",
        "biome.json",
        "biome.jsonc",
        ".biome.json",
        ".biome.jsonc",
        ".mypy.ini",
        "tsconfig.json",
        "tsconfig.app.json",
        "tsconfig.base.json",
        "tsconfig.node.json",
        "tsconfig.test.json",
        "vite.config.ts",
        ".yamllint.yml",
        ".markdownlint-cli2.jsonc",
        "docs/hooks.py",
    }
)


PROTECTED_FILES = (CHECKER_CONFIGS - {"pyproject.toml"}) | frozenset(
    {
        ".mcp.json",
        "Makefile",
        "CLAUDE.md",
        "AGENTS.md",
        "workflow_policy.py",
        "guard_gated_mutations.py",
        ".gitattributes",
        ".gitmodules",
    }
)
SESSION_PROFILES = {"ch05": "implementer", "ch06": "verification", "ch07": "documentation", "ch08": "reviewer"}


# Module names are exact path components, never substring matches.
SECURITY_MODULES = frozenset(
    {"auth", "authn", "authz", "authentication", "authorization", "security", "permissions", "access_control"}
)


def derived_factors(paths: list[str] | tuple[str, ...]) -> set[str]:
    """Classify repository-relative paths, including both endpoints of a rename."""
    factors = set()
    for path in paths:
        parts = path.casefold().split("/")
        if path.startswith(("backend/alembic/", "backend/app/alembic/")):
            factors.add("migration")
        if parts[0] in {".claude", ".github"} or parts[-1] in CHECKER_CONFIGS or path.casefold() in CHECKER_CONFIGS:
            factors.add("infrastructure")
        if parts[0] == "frontend":
            factors.add("user-interface")
        if parts[0] in {"backend", "frontend"} and any(part.split(".")[0] in SECURITY_MODULES for part in parts[1:]):
            factors.add("security")
    return factors


def effective_policy(profile: str, declared: list[str], paths: list[str]) -> tuple[str, list[str]]:
    """Preserve the declared floor and strengthen it with the complete candidate diff."""
    factors = sorted(set(declared) | derived_factors(paths))
    selected = profile if profile in PROFILE_ORDER else "critical"
    if factors:
        selected = min(selected, recommend_profile(factors), key=PROFILE_ORDER.index)
    return selected, factors
