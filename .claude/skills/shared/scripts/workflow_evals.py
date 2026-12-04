"""Run deterministic planted-defect evaluations for ELIMS workflow policy."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
SHARED = SCRIPTS.parent
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import (  # noqa: E402
    POLICY_VERSION,
    evidence_contract,
    evidence_gaps,
    profile_is_reduction,
    recommend_profile,
)


@dataclass(frozen=True)
class EvaluationResult:
    case: str
    passed: bool
    recommended_profile: str
    underclassified: bool
    missing_evidence: tuple[str, ...]
    failures: tuple[str, ...]


def evaluate_case(case: dict[str, Any]) -> EvaluationResult:
    """Evaluate one planted case against its expected policy findings."""
    factors = set(case.get("factors", []))
    selected = str(case.get("selected_profile", "unknown"))
    recommended = recommend_profile(factors)
    underclassified = profile_is_reduction(selected, recommended)
    effective = recommended if underclassified else selected
    required = evidence_contract(effective, factors)
    missing = evidence_gaps(required, case.get("declared_evidence", {}))

    failures = []
    if recommended != case.get("expected_profile"):
        failures.append(f"profile: expected {case.get('expected_profile')}, got {recommended}")
    if underclassified is not case.get("expect_underclassified"):
        failures.append(f"underclassified: expected {case.get('expect_underclassified')}, got {underclassified}")
    expected_missing = tuple(sorted(case.get("expected_missing", [])))
    if tuple(sorted(missing)) != expected_missing:
        failures.append(f"missing evidence: expected {expected_missing}, got {tuple(sorted(missing))}")
    return EvaluationResult(
        case=str(case.get("id", "unnamed")),
        passed=not failures,
        recommended_profile=recommended,
        underclassified=underclassified,
        missing_evidence=missing,
        failures=tuple(failures),
    )


def run(path: Path) -> list[EvaluationResult]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("evaluation file must contain a JSON list")
    return [evaluate_case(case) for case in data]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "path",
        type=Path,
        nargs="?",
        default=Path(".claude/evals/product/policy-cases.json"),
    )
    args = parser.parse_args(argv)
    try:
        results = run(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    report = {
        "policy_version": POLICY_VERSION,
        "passed": sum(result.passed for result in results),
        "total": len(results),
        "results": [asdict(result) for result in results],
    }
    print(json.dumps(report, indent=2))
    return 0 if all(result.passed for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
