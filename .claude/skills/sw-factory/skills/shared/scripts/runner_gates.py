"""Pure chapter evidence decisions. The caller obtains file lists and receipts."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ChapterRun:
    key: str
    command: str
    success: str
    verdicts: tuple[str, ...]
    # Load the project MCP servers (Playwright) only in sessions whose skills drive the local app.
    browser: bool = False
    # Verification and acceptance evidence is never reused from an earlier check run (run_check.py).
    fresh_evidence: bool = False


ESCALATED = "verification-and-validation-escalated"
ESCALATION_STOP = "verification-confidence-escalate"

CHAPTERS = {
    "ch05": ChapterRun(
        "ch05",
        "/implementation-orchestrator",
        "implementation-complete",
        ("implementation-complete", "implementation-blocked"),
    ),
    "ch06": ChapterRun(
        "ch06",
        "/verification-and-validation-orchestrator",
        "verified-and-agent-validated",
        ("verified-and-agent-validated", ESCALATED, "verification-and-validation-blocked"),
        browser=True,
        fresh_evidence=True,
    ),
    "ch07": ChapterRun(
        "ch07",
        "/technical-documentation-orchestrator",
        "documentation-complete",
        ("documentation-complete", "documentation-blocked"),
    ),
    "ch08": ChapterRun(
        "ch08",
        "/human-acceptance-orchestrator",
        "ready-for-human-acceptance",
        ("ready-for-human-acceptance", "human-acceptance-blocked", "human-accepted", "human-rejected"),
        browser=True,
        fresh_evidence=True,
    ),
}


def parse_verdict(text: str, chapter: ChapterRun) -> str | None:
    lines: list[str] = re.findall(r"^[ \t]*VERDICT:[ \t]*`?([a-z-]+)`?[ \t]*\r?$", text, re.MULTILINE)
    return lines[0] if len(lines) == 1 and lines[0] in chapter.verdicts else None


def changed_paths(tracked: str, untracked: str) -> list[str]:
    return sorted(set(filter(None, (*tracked.splitlines(), *untracked.splitlines()))))


def verification_verdict(verdict: str, action: str) -> str:
    if action != "pass":
        return f"verification-confidence-{action}"
    if verdict == ESCALATED:
        return "verification-evidence-invalid: escalated without a recorded limitation"
    return verdict


def component_docs(ownership: list[str]) -> set[str]:
    """Resolve component documentation roots from explicit plan boundaries."""
    roots = set()
    for entry in ownership:
        parts = entry.removesuffix("/**").rstrip("/").split("/")
        if any(part in {"", ".", ".."} or "*" in part or "\\" in part for part in parts):
            continue
        if parts[0] in {"backend", "frontend"}:
            roots.add(parts[0] + "/docs/")
        elif parts[0] == "packages" and len(parts) >= 2:
            roots.add("/".join(parts[:2]) + "/docs/")
    return roots


def protected_path(path: str, files: frozenset[str], roots: tuple[str, ...], *, project_only: bool = False) -> bool:
    name = path.rsplit("/", 1)[-1]
    return (
        path.split("/", 1)[0] in roots
        or name in files
        or name.casefold() in files
        or path.casefold() in files
        or (name == "pyproject.toml" and not (path == name and project_only))
    )


def acceptance_plan_path(issue: int) -> str:
    return f"docs/product/traceability/ISSUE-{issue}-e2e-plan.md"


def scope_violations(
    profile: str,
    paths: list[str],
    ownership: list[str],
    declared: bool,
    approved: bool,
    receipt: str = "",
    *,
    protected_files: frozenset[str],
    protected_roots: tuple[str, ...],
    project_only: bool = False,
    local_id: str = "",
    issue: int | None = None,
    chapter: str = "",
    security_review: bool = False,
) -> list[str]:
    component_roots = tuple(component_docs(ownership)) if profile == "documentation" else ()
    evidence = "docs/product/traceability/"
    matrix = f"{evidence}{local_id}.md" if re.fullmatch(r"ISSUE-[0-9]+", local_id) else None

    def allowed(path: str) -> bool:
        parts = path.split("/")
        if any(p in {"", ".", ".."} for p in parts) or not path.isprintable() or "\\" in path:
            return False
        name = parts[-1]
        protected = protected_path(path, protected_files, protected_roots, project_only=project_only)
        if path.startswith("docs/product/issues/") and path.endswith(".publication.json"):
            return False
        if path.startswith(".claude/learning/observations/"):
            return False
        if protected and not (declared and approved):
            return False
        if profile == "reviewer":
            return chapter == "ch08" and type(issue) is int and issue > 0 and path == acceptance_plan_path(issue)
        if profile in {"implementer", "verification"} and path.startswith(evidence):
            if path == matrix:
                return True
            if profile == "implementer":
                return False
            if (
                security_review
                and type(issue) is int
                and issue > 0
                and path == f"{evidence}ISSUE-{issue}-security.json"
            ):
                return True
        if profile == "implementer":
            if "tests" in parts[:-1] or (name.startswith("test_") and name.endswith(".py")):
                return True
            for entry in ownership:
                prefix = entry.removesuffix("/**").rstrip("/")
                if prefix and (path == prefix or path.startswith(prefix + "/")):
                    return True
        if profile == "analyst":
            return path.startswith(("docs/product/", "docs/specifications/", "docs/decisions/"))
        if profile == "documentation":
            if path.casefold().startswith(evidence):
                return path == receipt and bool(
                    re.fullmatch(r"docs/product/traceability/ISSUE-[1-9][0-9]*-ch07\.json", path)
                )
            if path.casefold().startswith(("docs/product/changes/", "docs/decisions/assessments/")):
                return False
            if path.startswith("docs/") and {"approved", "accepted"}.intersection(path.casefold().split("/")):
                return False
            if re.match(r"^(?:backend|frontend|packages/[^/]+)/docs/", path):
                return path.startswith(component_roots) and name.endswith(".md")
            return path.startswith("docs/") or name == "README.md"
        if profile == "electronics" and path.startswith("hardware/"):
            return True
        return profile in {"verification", "security", "validation", "electronics"} and path == receipt

    return sorted(path for path in paths if not allowed(path))
