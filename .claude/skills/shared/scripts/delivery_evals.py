"""Run planted-failure evaluations across delivery Chapters 6 through 8."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import assess_documentation  # noqa: E402
import assess_verification  # noqa: E402
import merge_readiness  # noqa: E402


@dataclass(frozen=True)
class DeliveryEvaluation:
    case: str
    stage: str
    passed: bool
    actual: dict[str, Any]
    expected: dict[str, Any]


def evaluate(case: dict[str, Any]) -> DeliveryEvaluation:
    stage = str(case.get("stage"))
    receipt = case.get("receipt")
    if not isinstance(receipt, dict):
        raise ValueError(f"{case.get('id', 'unnamed')}: receipt must be an object")
    if stage == "verification":
        context = case.get("context", {})
        result = assess_verification.assess(
            receipt,
            expected_profile=context.get("profile"),
            expected_anchor=context.get("anchor"),
            expected_factors=context.get("factors"),
        )
    elif stage == "documentation":
        result = assess_documentation.assess(receipt)
    elif stage == "merge":
        result = merge_readiness.assess(receipt)
    else:
        raise ValueError(f"unknown delivery evaluation stage: {stage}")
    actual = asdict(result)
    expected = case.get("expected", {})
    if not isinstance(expected, dict):
        raise ValueError("expected must be an object")
    passed = all(actual.get(key) == value for key, value in expected.items())
    return DeliveryEvaluation(str(case.get("id", "unnamed")), stage, passed, actual, expected)


def run(path: Path) -> list[DeliveryEvaluation]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list):
        raise ValueError("evaluation file must contain a JSON list")
    return [evaluate(case) for case in value]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "path",
        type=Path,
        nargs="?",
        default=Path(".claude/evals/delivery/safety-cases.json"),
    )
    args = parser.parse_args(argv)
    try:
        results = run(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    report = {
        "passed": sum(item.passed for item in results),
        "total": len(results),
        "results": [asdict(r) for r in results],
    }
    print(json.dumps(report, indent=2))
    return 0 if all(item.passed for item in results) else 1


if __name__ == "__main__":
    sys.exit(main())
