"""ELIMS software-factory helpers for the Claude Code status line and slash commands.

Usage:

- ``elims_factory.py statusline``: Claude Code ``statusLine`` command. Reads the
  session JSON from stdin and prints one line: chapter, issue, Project status,
  branch, and model.
- ``elims_factory.py pipeline``: prints the chapter 01-08 board for the current
  branch and the next human gate.
- ``elims_factory.py gate -- <command>``: runs the PreToolUse guard on a command
  without executing it and prints the decision.
- ``elims_factory.py refresh <issue>``: refreshes the cached Project status.
  The status line starts this in the background so it never waits on GitHub.

The script only reads from git and GitHub. It never mutates either.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

CACHE_TTL_SECONDS = 300
TRANSCRIPT_TAIL_BYTES = 2_000_000
READY_LABEL = "rdy-to-implement"
BRANCH_PATTERN = re.compile(r"^(?:feat|fix|refactor|docs|test|chore|security|perf|migration)/(\d+)-")


@dataclass(frozen=True)
class Chapter:
    number: int
    title: str
    statuses: tuple[str, ...]
    gate: str


CHAPTERS: tuple[Chapter, ...] = (
    Chapter(1, "Discovery", (), "Human PRD approval (/approve)"),
    Chapter(2, "Definition", (), "Human definition approval (/approve spec + architecture)"),
    Chapter(3, "Product validation", (), "Independent product review"),
    Chapter(4, "Delivery planning", ("Backlog", "Ready to implement"), "Human plan approval (covers label waves)"),
    Chapter(5, "Implementation", ("Implementation",), "Independent code review"),
    Chapter(
        6,
        "Verification & validation",
        ("Technical verification", "Agent system validation"),
        "Verification evidence",
    ),
    Chapter(7, "Technical documentation", ("Technical documentation",), "Documentation review"),
    Chapter(8, "Human acceptance", ("Human acceptance", "Ready to merge"), "/accept (skipped for risk:low)"),
)

RESET, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
CYAN, GREEN, YELLOW, RED = "\033[36m", "\033[32m", "\033[33m", "\033[31m"


def project_dir() -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[4]


def skills_dir() -> Path:
    return project_dir() / ".claude" / "skills"


def skill_chapters(root: Path | None = None) -> dict[str, int]:
    """Map each skill name to its chapter number, read from ``NN-...`` folder names."""
    root = root or skills_dir()
    mapping: dict[str, int] = {}
    for skill_file in root.glob("[0-9][0-9]-*/SKILL.md"):
        chapter = int(skill_file.parent.name[:2])
        mapping[skill_file.parent.name] = chapter
        match = re.search(r"^name:\s*(\S+)", skill_file.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            mapping[match.group(1)] = chapter
    return mapping


def issue_from_branch(branch: str | None) -> int | None:
    match = BRANCH_PATTERN.match(branch or "")
    return int(match.group(1)) if match else None


def chapter_for_status(status: str | None) -> Chapter | None:
    return next((chapter for chapter in CHAPTERS if status in chapter.statuses), None)


def chapter_by_number(number: int | None) -> Chapter | None:
    return next((chapter for chapter in CHAPTERS if chapter.number == number), None)


def last_skill(transcript_path: str | None) -> str | None:
    """Return the name of the most recent skill invoked in the session transcript."""
    if not transcript_path:
        return None
    path = Path(transcript_path)
    try:
        with path.open("rb") as handle:
            handle.seek(max(0, path.stat().st_size - TRANSCRIPT_TAIL_BYTES))
            text = handle.read().decode("utf-8", errors="ignore")
    except OSError:
        return None
    found: str | None = None
    for line in text.splitlines():
        if '"Skill"' not in line and "<command-name>" not in line:
            continue
        found = _skill_in_line(line) or found
    return found


def _skill_in_line(line: str) -> str | None:
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return None
    content = entry.get("message", {}).get("content")
    if isinstance(content, str):
        match = re.search(r"<command-name>/?([\w:-]+)</command-name>", content)
        return match.group(1) if match else None
    found = None
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Skill":
            skill = block.get("input", {}).get("skill")
            found = skill if isinstance(skill, str) else found
    return found


def run(command: list[str], timeout: float = 5) -> str | None:
    try:
        result = subprocess.run(  # noqa: S603 - fixed read-only git and gh commands
            command, capture_output=True, text=True, timeout=timeout, check=False, cwd=project_dir()
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def current_branch() -> str | None:
    return run(["git", "rev-parse", "--abbrev-ref", "HEAD"])


def cache_path() -> Path:
    git_dir = run(["git", "rev-parse", "--absolute-git-dir"])
    return Path(git_dir or project_dir()) / "elims-factory-cache.json"


def read_cache() -> dict[str, dict[str, object]]:
    try:
        data = json.loads(cache_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def fetch_issue_state(issue: int) -> dict[str, object] | None:
    """Read the Project status and gate label of an issue with the GitHub CLI."""
    raw = run(["gh", "issue", "view", str(issue), "--json", "projectItems,labels,title"], timeout=15)
    if raw is None:
        return None
    data = json.loads(raw)
    statuses = [
        item.get("status", {}).get("name")
        for item in data.get("projectItems", [])
        if isinstance(item.get("status"), dict)
    ]
    labels = [label.get("name") for label in data.get("labels", [])]
    return {
        "status": next((status for status in statuses if status), None),
        "ready": READY_LABEL in labels,
        "title": data.get("title", ""),
        "fetched": time.time(),
    }


def refresh(issue: int) -> None:
    state = fetch_issue_state(issue)
    if state is None:
        return
    cache = read_cache()
    cache[str(issue)] = state
    try:
        cache_path().write_text(json.dumps(cache), encoding="utf-8")
    except OSError:
        return


def issue_state(issue: int, *, wait: bool = False) -> dict[str, object] | None:
    """Return the cached issue state and refresh it when it is stale."""
    cached = read_cache().get(str(issue))
    fetched = cached.get("fetched", 0) if cached else 0
    stale = not isinstance(fetched, int | float) or time.time() - fetched > CACHE_TTL_SECONDS
    if stale and wait:
        refresh(issue)
        return read_cache().get(str(issue))
    if stale:
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        flags: dict[str, int | bool] = {"creationflags": no_window} if os.name == "nt" else {"start_new_session": True}
        with contextlib.suppress(OSError):
            subprocess.Popen(  # noqa: S603 - this script, fixed arguments
                [sys.executable, __file__, "refresh", str(issue)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=project_dir(),
                **flags,  # type: ignore[call-overload]
            )
    return cached


def current_chapter(skill: str | None, state: dict[str, object] | None) -> Chapter | None:
    """Prefer the skill in use. Fall back to the GitHub Project status."""
    if skill:
        chapter = chapter_by_number(skill_chapters().get(skill.split(":")[-1]))
        if chapter:
            return chapter
    status = state.get("status") if state else None
    return chapter_for_status(status if isinstance(status, str) else None)


def statusline(payload: dict[str, object]) -> str:
    branch = current_branch()
    issue = issue_from_branch(branch)
    state = issue_state(issue) if issue else None
    transcript = payload.get("transcript_path")
    chapter = current_chapter(last_skill(transcript if isinstance(transcript, str) else None), state)

    parts = []
    if chapter:
        parts.append(f"{BOLD}{CYAN}Ch.{chapter.number:02d} {chapter.title}{RESET}")
    else:
        parts.append(f"{DIM}no factory stage{RESET}")
    if issue:
        text = f"#{issue}"
        status = state.get("status") if state else None
        if status:
            text += f" {status}"
        if state and state.get("ready"):
            text += f" {GREEN}✓ {READY_LABEL}{RESET}"
        elif state and chapter and chapter.number >= 5:
            text += f" {RED}✗ {READY_LABEL}{RESET}"
        parts.append(text)
    if branch:
        colour = RED if branch in {"main", "master"} else YELLOW
        parts.append(f"{colour}{branch}{RESET}")
    model = payload.get("model")
    if isinstance(model, dict) and model.get("display_name"):
        parts.append(f"{DIM}{model['display_name']}{RESET}")
    return " · ".join(parts)


def pipeline() -> str:
    branch = current_branch()
    issue = issue_from_branch(branch)
    state = issue_state(issue, wait=True) if issue else None
    status = state.get("status") if state else None
    chapter = chapter_for_status(status if isinstance(status, str) else None)

    lines = [f"ELIMS software factory · branch `{branch or 'unknown'}`"]
    if issue:
        title = f" {state['title']}" if state and state.get("title") else ""
        lines.append(f"Issue #{issue}{title} · Project status: {status or 'unknown'}")
        if state is None:
            lines.append("GitHub status unavailable: check `gh auth status`.")
    else:
        lines.append("Branch does not follow `<type>/<issue>-<scope>-<slug>`: stage taken from the session only.")
    lines.append("")
    for item in CHAPTERS:
        if chapter and item.number < chapter.number:
            mark = "✓"
        elif chapter and item.number == chapter.number:
            mark = "▶"
        else:
            mark = "·"
        lines.append(f"{mark} {item.number:02d} {item.title:<26} gate: {item.gate}")
    if chapter:
        lines += ["", f"Next human or independent gate: {chapter.gate}."]
    if state and not state.get("ready") and chapter and chapter.number >= 5:
        lines.append(f"Warning: issue is past chapter 4 but has no `{READY_LABEL}` label.")
    return "\n".join(lines)


def load_guard() -> ModuleType:
    path = Path(__file__).with_name("guard_gated_mutations.py")
    spec = importlib.util.spec_from_file_location("guard_gated_mutations", path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def gate(command: str) -> str:
    decision = load_guard().evaluate(command)
    if decision is None:
        return f"allow: `{command}` is not gated."
    verdict, reason = decision
    return f"{verdict}: {reason}"


def main(argv: list[str]) -> int:
    action = argv[0] if argv else "statusline"
    if action == "statusline":
        try:
            payload = json.load(sys.stdin)
        except json.JSONDecodeError:
            payload = {}
        print(statusline(payload if isinstance(payload, dict) else {}))
    elif action == "pipeline":
        print(pipeline())
    elif action == "gate":
        words = argv[1:]
        words = words[1:] if words[:1] == ["--"] else words
        if not words:
            print("Usage: elims_factory.py gate -- <command>")
            return 2
        print(gate(" ".join(words)))
    elif action == "refresh" and len(argv) > 1 and argv[1].isdigit():
        refresh(int(argv[1]))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
