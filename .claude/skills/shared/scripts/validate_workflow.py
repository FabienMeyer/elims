"""Validate machine-checkable ELIMS workflow artifact invariants.

This script deliberately checks only objective repository facts. Human approval,
review quality, and runtime correctness remain decisions backed by evidence.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FRONTMATTER = re.compile(r"\A---\r?\n(?P<body>.*?)\r?\n---(?:\r?\n|\Z)", re.DOTALL)
TABLE_DATA_ROW = re.compile(r"^\|\s*[^|]+\|", re.MULTILINE)
UNVERIFIED = "[UNVERIFIED]"


@dataclass(frozen=True)
class Finding:
    path: Path
    message: str

    def __str__(self) -> str:
        return f"{self.path.as_posix()}: {self.message}"


def parse_scalar(value: str) -> Any:
    value = value.strip()
    if value in {"null", "~"}:
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    if value.startswith("[") and value.endswith("]"):
        try:
            return ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return [item.strip() for item in value[1:-1].split(",") if item.strip()]
    return value.strip("'\"")


def read_artifact(path: Path) -> tuple[dict[str, Any], str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise ValueError("missing YAML frontmatter")
    metadata: dict[str, Any] = {}
    for line in match.group("body").splitlines():
        if not line or line.startswith((" ", "\t", "#")) or ":" not in line:
            continue
        key, value = line.split(":", 1)
        metadata[key.strip()] = parse_scalar(value)
    return metadata, text[match.end() :]


def require_fields(path: Path, metadata: dict[str, Any], fields: tuple[str, ...]) -> list[Finding]:
    return [Finding(path, f"missing required frontmatter field '{field}'") for field in fields if field not in metadata]


def validate_approval(path: Path, metadata: dict[str, Any]) -> list[Finding]:
    if metadata.get("status") not in {"approved", "frozen"}:
        return []
    findings = []
    for field in ("approved_by", "approved_at"):
        if metadata.get(field) in {None, "", "unassigned"}:
            findings.append(Finding(path, f"status '{metadata.get('status')}' requires '{field}'"))
    return findings


def validate_prd(path: Path, metadata: dict[str, Any], body: str) -> list[Finding]:
    findings = require_fields(path, metadata, ("id", "status", "owner"))
    findings.extend(validate_approval(path, metadata))
    frozen = metadata.get("frozen") is True
    if frozen != (metadata.get("status") == "frozen"):
        findings.append(Finding(path, "'status: frozen' and 'frozen: true' must be used together"))
    if frozen:
        for field in ("frozen_by", "frozen_at", "freeze_reason"):
            if metadata.get(field) in {None, "", "unassigned"}:
                findings.append(Finding(path, f"frozen PRD requires '{field}'"))

    size_result = re.search(r"\*\*Size result:\*\*\s*([^\r\n]+)", body)
    if size_result:
        exception = size_result.group(1).strip() == "exception-approved"
        requirement_count = count_table_rows(section(body, "Product requirements"))
        expectation_count = count_table_rows(section(body, "Quality expectations"))
        if requirement_count > 12 and not exception:
            findings.append(Finding(path, f"{requirement_count} product requirements exceed the limit of 12"))
        if expectation_count > 8 and not exception:
            findings.append(Finding(path, f"{expectation_count} quality expectations exceed the limit of 8"))
    return findings


def section(body: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}\s*$", body, re.MULTILINE | re.IGNORECASE)
    if not match:
        return ""
    following = re.search(r"^## ", body[match.end() :], re.MULTILINE)
    end = match.end() + following.start() if following else len(body)
    return body[match.end() : end]


def count_table_rows(text: str) -> int:
    rows = TABLE_DATA_ROW.findall(text)
    return max(0, len(rows) - 2)  # table header and delimiter


def validate_specification(path: Path, metadata: dict[str, Any], body: str) -> list[Finding]:
    findings = require_fields(path, metadata, ("id", "status", "owner", "related_prd"))
    findings.extend(validate_approval(path, metadata))
    if UNVERIFIED in body:
        for line_number, line in enumerate(body.splitlines(), start=1):
            if UNVERIFIED in line and line.startswith("|") and line.count("|") < 7:
                findings.append(Finding(path, f"line {line_number}: [UNVERIFIED] table row lacks lifecycle columns"))
    return findings


def validate_issue_plan(path: Path, metadata: dict[str, Any], body: str) -> list[Finding]:
    findings = require_fields(path, metadata, ("id", "status", "owner", "related_prd", "issue_review"))
    findings.extend(validate_approval(path, metadata))
    issue_type: str | None = None
    for line_number, line in enumerate(body.splitlines(), start=1):
        if line.startswith("- **Type:**"):
            issue_type = line.removeprefix("- **Type:**").strip().strip("`").lower()
        if line.startswith("- **Planned labels:**") and issue_type == "tracking" and "rdy-to-implement" in line:
            findings.append(Finding(path, f"line {line_number}: tracking issue cannot receive rdy-to-implement"))
    return findings


def validate_traceability(path: Path, metadata: dict[str, Any], body: str) -> list[Finding]:
    findings = require_fields(
        path,
        metadata,
        ("id", "status", "leaf_issue", "issue_plan", "related_prd", "related_specifications", "base_commit"),
    )
    if metadata.get("status") != "in-progress" and not metadata.get("base_commit"):
        findings.append(Finding(path, "completed phase status requires 'base_commit'"))
    if metadata.get("status") == "implementation-complete" and "| 5 | code-reviewer" not in body:
        findings.append(Finding(path, "implementation-complete requires a code-reviewer phase row"))
    return findings


def classify(path: Path) -> str | None:
    normalized = path.as_posix()
    if "/requirements/" in normalized:
        return "prd"
    if "/specifications/" in normalized:
        return "specification"
    if "/issue-plans/" in normalized:
        return "issue-plan"
    if "/traceability/" in normalized:
        return "traceability"
    return None


def discover(root: Path) -> list[Path]:
    patterns = (
        "docs/product/requirements/**/*.md",
        "docs/specifications/**/*.md",
        "docs/product/issue-plans/**/*.md",
        "docs/product/traceability/**/*.md",
    )
    return sorted(
        {path for pattern in patterns for path in root.glob(pattern) if path.is_file() and path.name != "index.md"}
    )


def validate(root: Path, paths: list[Path]) -> list[Finding]:
    findings: list[Finding] = []
    for path in paths:
        artifact_type = classify(path)
        if artifact_type is None:
            continue
        try:
            metadata, body = read_artifact(path)
        except (OSError, UnicodeError, ValueError) as error:
            findings.append(Finding(path, str(error)))
            continue
        validator = {
            "prd": validate_prd,
            "specification": validate_specification,
            "issue-plan": validate_issue_plan,
            "traceability": validate_traceability,
        }[artifact_type]
        findings.extend(validator(path.relative_to(root), metadata, body))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path, help="Artifacts to validate; defaults to all workflow artifacts")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    paths = [path if path.is_absolute() else root / path for path in args.paths] or discover(root)
    findings = validate(root, paths)
    for finding in findings:
        print(finding)
    if findings:
        print(f"workflow validation failed with {len(findings)} finding(s)", file=sys.stderr)
        return 1
    print(f"workflow validation passed for {len(paths)} artifact(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
