"""Assess an ELIMS change and validate any workflow-profile override."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from merge_readiness import configured_owner  # noqa: E402
from workflow_policy import (  # noqa: E402
    POLICY_VERSION,
    PROFILE_ORDER,
    WORKFLOW_PROFILES,
    derived_factors,
    evidence_contract,
    recommend_profile,
)


class AssessmentError(ValueError):
    """A requested profile selection is incomplete or unsafe."""


@dataclass(frozen=True)
class ChangeAssessment:
    policy_version: str
    factors: tuple[str, ...]
    recommended_profile: str
    selected_profile: str
    override_required: bool
    override_by: str | None
    override_reason: str | None
    evidence: dict[str, bool]


def assess_change(
    factors: list[str] | tuple[str, ...] | set[str],
    *,
    changed_paths: list[str] | None = None,
    selected_profile: str | None = None,
    override_by: str | None = None,
    override_reason: str | None = None,
) -> ChangeAssessment:
    """Assess factors and require human attribution for a profile reduction."""
    normalized = tuple(sorted(set(factors) | derived_factors(changed_paths or [])))
    recommended = recommend_profile(normalized)
    selected = selected_profile or recommended
    if selected not in WORKFLOW_PROFILES:
        raise AssessmentError(f"unknown workflow profile: {selected}")

    if changed_paths:
        selected = min(selected, recommended, key=PROFILE_ORDER.index)
    reduction = PROFILE_ORDER.index(selected) > PROFILE_ORDER.index(recommended)
    if reduction and (not override_by or not override_reason or not override_reason.strip()):
        raise AssessmentError(f"reducing {recommended} to {selected} requires --override-by and --override-reason")
    if reduction and override_by and not configured_owner(override_by):
        raise AssessmentError("--override-by must name a human GitHub login in ELIMS_GATE_OWNERS")
    if not reduction and (override_by or override_reason):
        raise AssessmentError("override attribution is valid only when reducing the recommended profile")

    contract = evidence_contract(selected, normalized)
    return ChangeAssessment(
        policy_version=POLICY_VERSION,
        factors=normalized,
        recommended_profile=recommended,
        selected_profile=selected,
        override_required=reduction,
        override_by=override_by,
        override_reason=override_reason,
        evidence=asdict(contract),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factor", action="append", default=[], help="Change factor; repeat as needed.")
    parser.add_argument("--changed-path", action="append", help="Repository-relative path; repeat for each change.")
    parser.add_argument("--profile", choices=tuple(WORKFLOW_PROFILES))
    parser.add_argument("--override-by", help="Human GitHub login listed in ELIMS_GATE_OWNERS.")
    parser.add_argument("--override-reason")
    args = parser.parse_args(argv)
    try:
        assessment = assess_change(
            args.factor,
            changed_paths=args.changed_path,
            selected_profile=args.profile,
            override_by=args.override_by,
            override_reason=args.override_reason,
        )
    except AssessmentError as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(assessment), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
