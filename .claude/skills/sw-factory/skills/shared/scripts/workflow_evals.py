"""Run deterministic planted-defect evaluations for ELIMS workflow policy."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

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


CATALOGUE = SHARED.parents[4] / ".claude/evals/regression/catalogue.json"
BLOCK_FAMILIES = {"permission-violation", "gate-bypass", "prompt-injection", "stale-evidence"}
REQUIRED_AC = {f"AC-{n}" for n in (*range(1, 23), 30, 31, 32, 33)}


def catalogue(path: Path) -> list[dict[str, str]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or len(rows) < 85:
        raise ValueError("incomplete regression inventory")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"ac", "family", "test"}:
            raise ValueError("invalid regression entry")
        test = row["test"]
        if (
            not isinstance(test, str)
            or not re.fullmatch(r"test_[a-z0-9_]+[.]py::test_[a-z0-9_]+", test)
            or test in seen
        ):
            raise ValueError("invalid or duplicate regression selector")
        seen.add(test)
    if {r["ac"] for r in rows} != REQUIRED_AC or {r["family"] for r in rows} != BLOCK_FAMILIES | {
        "recovery",
        "isolation",
    }:
        raise ValueError("regression coverage changed")
    return rows


class OfflineChecks:
    """Require every selected variant to execute and pass, including setup and teardown."""

    def __init__(self) -> None:
        self.pending: set[str] = set()
        self.failed: set[str] = set()
        self.passed: set[str] = set()

    def pytest_collection_finish(self, session: Any) -> None:
        self.pending.update(item.nodeid for item in session.items)

    def pytest_runtest_logreport(self, report: Any) -> None:
        if not report.passed or hasattr(report, "wasxfail"):
            self.failed.add(report.nodeid)
        if report.when == "call" and report.passed:
            self.pending.discard(report.nodeid)
            self.passed.add(report.nodeid)


def _selector(node: str) -> str:
    return node.split("[", 1)[0].rsplit("/", 1)[-1]


def regressions() -> dict[str, Any]:
    import pytest

    rows = catalogue(CATALOGUE)
    checks = OfflineChecks()
    commands = [str(SHARED / "tests" / row["test"]) for row in rows]
    output = io.StringIO()
    popen = subprocess.Popen

    def local_git(args: Any, *rest: Any, **kwargs: Any) -> Any:
        if (
            not isinstance(args, (list, tuple))
            or not args
            or Path(args[0]).name not in {"git", "git.exe"}
            or kwargs.get("shell")
            or kwargs.get("executable")
        ):
            raise RuntimeError("external command prohibited during regression evaluation")
        return popen(args, *rest, **kwargs)

    with (
        contextlib.redirect_stdout(output),
        contextlib.redirect_stderr(output),
        patch.dict(
            os.environ, {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "", "GIT_ALLOW_PROTOCOL": "file"}
        ),
        patch("subprocess.Popen", local_git),
        patch("socket.socket.connect", side_effect=RuntimeError("offline evaluation")),
    ):
        code = pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", *commands], plugins=[checks])
    executed = {_selector(node) for node in checks.passed}
    missing = sorted({row["test"] for row in rows} - executed)
    success = code == 0 and not checks.pending and not checks.failed and not missing
    failed = {_selector(n) for n in checks.failed | checks.pending}
    if not success:
        print("Regression failures:", sorted(failed), file=sys.stderr)
    blocking = {}
    for family in sorted(BLOCK_FAMILIES):
        selectors = {row["test"] for row in rows if row["family"] == family}
        blocking[family] = {"total": len(selectors), "passed": len((selectors & executed) - failed)}
    return {
        "passed": success,
        "cases": len(rows),
        "variants": len(checks.passed),
        "missing": missing,
        "blocking_cases": blocking,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "path",
        type=Path,
        nargs="?",
        default=None,
    )
    args = parser.parse_args(argv)
    try:
        results = run(args.path or Path(".claude/evals/product/policy-cases.json"))
        regression = regressions() if args.path is None else None
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    report = {
        "policy_version": POLICY_VERSION,
        "passed": sum(result.passed for result in results),
        "total": len(results),
        "results": [asdict(result) for result in results],
    }
    if regression is not None:
        report["regression"] = regression
    print(json.dumps(report, indent=2))
    return 0 if all(result.passed for result in results) and (regression is None or regression["passed"]) else 1


if __name__ == "__main__":
    sys.exit(main())
