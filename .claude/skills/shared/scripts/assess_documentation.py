"""Assess Chapter 7 documentation impact, freshness, and review evidence."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any

SHARED = Path(__file__).resolve().parents[1]
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from workflow_policy import POLICY_VERSION  # noqa: E402

DOC_NAMES = {"changelog.md", "readme.md", "mkdocs.yml", "mkdocs.yaml"}


class DocumentationReceiptError(ValueError):
    """The documentation receipt is malformed."""


@dataclass(frozen=True)
class DocumentationAssessment:
    action: str
    required_deliverables: tuple[str, ...]
    blockers: tuple[str, ...]


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_documentation_path(value: str) -> bool:
    path = PurePosixPath(value.replace("\\", "/"))
    lowered = path.name.lower()
    return (
        "docs" in {part.lower() for part in path.parts}
        or lowered in DOC_NAMES
        or path.suffix.lower()
        in {
            ".md",
            ".mdx",
            ".rst",
        }
    )


def required_deliverables(changed_files: list[str], factors: list[str]) -> tuple[str, ...]:
    """Infer the minimum reader-facing documentation surfaces."""
    paths = [value.replace("\\", "/").lower() for value in changed_files if not is_documentation_path(value)]
    selected = set(factors)
    required: set[str] = set()
    if "user-interface" in selected or any(path.startswith("frontend/") for path in paths):
        required.add("user-guidance")
    if "public-behavior" in selected or any("/api/" in path or "/routes/" in path for path in paths):
        required.add("api-or-behavior-reference")
    if any(path.startswith("packages/elims-cli/") for path in paths):
        required.add("cli-reference")
    if selected & {"deployment", "infrastructure", "production"} or any(
        path.startswith("config/") or "compose" in path or "dockerfile" in path or path.endswith(".env.example")
        for path in paths
    ):
        required.add("operations-and-configuration")
    if "migration" in selected or any("migration" in path or "alembic" in path for path in paths):
        required.add("migration-and-rollback")
    return tuple(sorted(required))


def assess(
    receipt: dict[str, Any],
    expected_profile: str | None = None,
    expected_factors: list[str] | None = None,
    expected_implementation_anchor: str | None = None,
    expected_documentation_anchor: str | None = None,
    expected_documentation_files: list[str] | None = None,
) -> DocumentationAssessment:
    factors = receipt.get("factors", [])
    changed = receipt.get("implementation_files", [])
    doc_files = receipt.get("documentation_files", [])
    for name, value in (("factors", factors), ("implementation_files", changed), ("documentation_files", doc_files)):
        if not isinstance(value, list) or not all(_text(item) for item in value):
            raise DocumentationReceiptError(f"{name} must be a list of non-empty strings")

    required = required_deliverables(changed, factors)
    blockers: list[str] = []
    if receipt.get("policy_version") != POLICY_VERSION:
        blockers.append(f"policy_version must be {POLICY_VERSION}")
    if expected_profile and receipt.get("workflow_profile") != expected_profile:
        blockers.append(f"workflow_profile must match the approved profile {expected_profile}")
    if expected_factors is not None and set(factors) != set(expected_factors):
        blockers.append("factors do not match the approved leaf factors")
    if expected_implementation_anchor and receipt.get("implementation_anchor") != expected_implementation_anchor:
        blockers.append("implementation_anchor does not match the verified Chapter 6 tree")
    if expected_documentation_anchor and receipt.get("documentation_anchor") != expected_documentation_anchor:
        blockers.append("documentation_anchor does not match the final documentation tree")
    if expected_documentation_files is not None and set(doc_files) != set(expected_documentation_files):
        blockers.append("documentation_files do not match the Chapter 7 diff")
    non_docs = sorted(path for path in doc_files if not is_documentation_path(path))
    if non_docs:
        blockers.append(f"Chapter 7 changed non-documentation files: {', '.join(non_docs)}")

    actors = receipt.get("actors", {})
    if not isinstance(actors, dict):
        raise DocumentationReceiptError("actors must be an object")
    writer, reviewer = actors.get("writer"), actors.get("reviewer")
    if not _text(writer) or not _text(reviewer) or writer == reviewer:
        blockers.append("writer and reviewer require distinct non-empty identities")
    if receipt.get("writer_verdict") not in {"documented", "not-applicable"}:
        blockers.append("writer_verdict must be documented or not-applicable")
    if receipt.get("reviewer_verdict") != "pass":
        blockers.append("reviewer_verdict must be pass")

    coverage = receipt.get("coverage", {})
    if not isinstance(coverage, dict):
        raise DocumentationReceiptError("coverage must be an object")
    for deliverable in required:
        files = coverage.get(deliverable)
        if not isinstance(files, list) or not files or not all(_text(item) for item in files):
            blockers.append(f"{deliverable}: required documentation coverage is missing")
        elif not set(files).issubset(set(doc_files)):
            blockers.append(f"{deliverable}: coverage references files outside the Chapter 7 diff")

    if receipt.get("writer_verdict") == "not-applicable":
        if required or doc_files or not _text(receipt.get("not_applicable_reason")):
            blockers.append("not-applicable requires no inferred deliverables, no documentation diff, and a reason")
    elif required and not doc_files:
        blockers.append("required reader-facing deliverables have no documentation changes")

    commands = receipt.get("validation_commands", [])
    if not isinstance(commands, list) or not all(_text(item) for item in commands):
        raise DocumentationReceiptError("validation_commands must be a list of non-empty strings")
    if doc_files and not commands:
        blockers.append("documentation changes require at least one validation command")
    return DocumentationAssessment("block" if blockers else "pass", required, tuple(blockers))


def load_and_assess(path: Path, **expected: Any) -> DocumentationAssessment:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise DocumentationReceiptError(f"cannot read documentation receipt: {error}") from error
    if not isinstance(value, dict):
        raise DocumentationReceiptError("documentation receipt must be an object")
    return assess(value, **expected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        result = load_and_assess(args.receipt)
    except DocumentationReceiptError as error:
        print(f"blocked: {error}", file=sys.stderr)
        return 2
    print(json.dumps(asdict(result), indent=2, sort_keys=True))
    return 0 if result.action == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
