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
    lines: list[str] = re.findall(r"^\s*VERDICT:\s*`?([a-z-]+)`?\s*$", text, re.MULTILINE)
    if lines:
        return lines[-1]
    found = [verdict for verdict in chapter.verdicts if re.search(rf"`?{re.escape(verdict)}`?", text)]
    return found[0] if len(found) == 1 else None


def changed_paths(tracked: str, untracked: str) -> list[str]:
    return sorted(set(filter(None, (*tracked.splitlines(), *untracked.splitlines()))))


def verification_verdict(verdict: str, action: str) -> str:
    if action != "pass":
        return f"verification-confidence-{action}"
    if verdict == ESCALATED:
        return "verification-evidence-invalid: escalated without a recorded limitation"
    return verdict
