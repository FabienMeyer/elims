"""Turn repeated review findings and overridden agent decisions into workflow lessons.

Reviewers report the pattern of each required finding in ``elims-observation``
blocks, and the product workflow records each human override of an
``[AGENT-DECISION]`` the same way (see ``rules/review-convergence.md`` and
``rules/autonomous-decisions.md``). Observations are stored, one JSON object per
line, in ``.claude/learning/observations/<source>.jsonl``; the AFK delivery
runner writes ``ISSUE-<n>.jsonl`` with each chapter's evidence.

This script counts each pattern across distinct sources. A pattern seen in at
least ``--threshold`` sources (default 3), or overridden by the human in at
least ``--override-threshold`` sources (default 2), becomes a lesson candidate.
``--write`` adds the candidates to ``.claude/learning/lessons.md``. The
``ELIMS learn`` workflow opens them as a pull request: merging it is the human
approval of the lessons, and every shaper, engineer, and reviewer reads the
file. A pattern already named in the file, including its Retired section, is
never proposed again.

No Claude session runs here: learning costs no plan usage.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import redact
from session_stream import authored_strings

LEARNING = Path(".claude/learning")
BLOCK = re.compile(r"```elims-observation[^\n]*\n(.*?)```", re.DOTALL)
PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
KNOWN = re.compile(r"<!-- pattern: ([a-z0-9-]+) -->")
INSERT = "<!-- new lessons -->"
CLASSES = frozenset({"required", "follow-up", "override"})


@dataclass(frozen=True)
class Observation:
    pattern: str
    lesson: str
    kind: str = "required"
    phase: str = ""
    components: tuple[str, ...] = ()
    source: str = ""

    def record(self) -> dict[str, Any]:
        data: dict[str, Any] = {"pattern": self.pattern, "class": self.kind, "lesson": self.lesson}
        if self.phase:
            data["phase"] = self.phase
        if self.components:
            data["components"] = list(self.components)
        return data


def parse(raw: Any, source: str = "") -> Observation | None:
    if not isinstance(raw, dict):
        return None
    pattern = str(raw.get("pattern") or "").strip().lower()
    lesson = " ".join(str(raw.get("lesson") or "").split())
    kind = str(raw.get("class") or "required").strip()
    if not PATTERN.match(pattern) or not lesson or kind not in CLASSES:
        return None
    components = raw.get("components") or []
    if isinstance(components, str):
        components = components.split(",")
    return Observation(
        pattern=pattern[:60],
        lesson=lesson[:300],
        kind=kind,
        phase=str(raw.get("phase") or "").strip(),
        components=tuple(str(name).strip() for name in components if str(name).strip()),
        source=source,
    )


def extract(text: str) -> list[Observation]:
    found: list[Observation] = []
    for block in BLOCK.findall(text):
        for line in block.splitlines():
            try:
                item = parse(json.loads(line))
            except json.JSONDecodeError:
                continue
            if item:
                found.append(item)
    return found


def extract_stream(stream: str) -> list[Observation]:
    """Return the observations in a ``stream-json`` session log, subagent reports included.

    The output of non-agent tools is skipped, so a template block in a rule file that an agent read
    does not count (``session_stream``).
    """
    found: list[Observation] = []
    for text in authored_strings(stream):
        if "elims-observation" in text:
            found.extend(extract(text))
    return found


def record(path: Path, observations: Iterable[Observation]) -> int:
    """Append new observations to a source file; return how many were added."""
    existing: set[str] = set()
    if path.is_file():
        existing = {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}
    lines = []
    for item in observations:
        line = json.dumps(redact.data(item.record()), sort_keys=True, ensure_ascii=False)
        if line not in existing:
            existing.add(line)
            lines.append(line)
    if lines:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return len(lines)


def observation_path(issue: int) -> str:
    return f"{LEARNING}/observations/ISSUE-{issue}.jsonl"


def canonical_observations(raw: bytes) -> bool:
    """Recognize only the bounded JSONL representation emitted by record()."""
    if not raw or len(raw) > 262144 or not raw.endswith(b"\n"):
        return False
    try:
        lines = raw[:-1].decode().split("\n")
        if len(set(lines)) != len(lines):
            return False
        for line in lines:
            item = parse(json.loads(line))
            if not item or not item.phase or json.dumps(item.record(), sort_keys=True, ensure_ascii=False) != line:
                return False
    except (ValueError, TypeError, RecursionError):
        return False
    return True


def candidate_paths(root: Path, paths: list[str], issues: list[int], base: str, tip: str = "HEAD") -> list[str]:
    """Exclude new regular observation files only after the session scope gate."""

    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=root)  # noqa: S603, S607

    excluded = set()
    for path in {observation_path(number) for number in issues}.intersection(paths):
        if git("ls-tree", base, "--", path):
            continue
        entry = git("ls-tree", "-l", tip, "--", path).split()
        if len(entry) != 5 or entry[:2] != [b"100644", b"blob"] or int(entry[3]) > 262144:
            continue
        if canonical_observations(git("cat-file", "blob", entry[2].decode())):
            excluded.add(path)
    return [path for path in paths if path not in excluded]


def collect(root: Path) -> list[Observation]:
    found: list[Observation] = []
    for path in sorted((root / LEARNING / "observations").glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                item = parse(json.loads(line), source=path.stem)
            except json.JSONDecodeError:
                continue
            if item:
                found.append(item)
    return found


@dataclass(frozen=True)
class Candidate:
    pattern: str
    lesson: str
    sources: tuple[str, ...]
    overrides: int

    def line(self) -> str:
        seen = ", ".join(self.sources)
        reason = f"{self.overrides} human override(s)" if self.overrides else f"seen in {len(self.sources)} sources"
        return redact.text(f"- {self.lesson} ({reason}: {seen}) <!-- pattern: {self.pattern} -->")


def candidates(
    observations: Iterable[Observation], known: set[str], threshold: int = 3, override_threshold: int = 2
) -> list[Candidate]:
    sources: dict[str, set[str]] = defaultdict(set)
    overridden: dict[str, set[str]] = defaultdict(set)
    lessons: dict[str, Counter[str]] = defaultdict(Counter)
    for item in observations:
        if item.pattern in known:
            continue
        sources[item.pattern].add(item.source)
        lessons[item.pattern][item.lesson] += 1
        if item.kind == "override":
            overridden[item.pattern].add(item.source)
    found = []
    for pattern, seen in sources.items():
        if len(seen) >= threshold or len(overridden[pattern]) >= override_threshold:
            lesson = lessons[pattern].most_common(1)[0][0]
            found.append(Candidate(pattern, lesson, tuple(sorted(seen)), len(overridden[pattern])))
    return sorted(found, key=lambda c: (-c.overrides, -len(c.sources), c.pattern))


def known_patterns(text: str) -> set[str]:
    return set(KNOWN.findall(text))


def add_lessons(text: str, found: list[Candidate]) -> str:
    if not found:
        return text
    lines = "\n".join(candidate.line() for candidate in found)
    if INSERT in text:
        return text.replace(INSERT, f"{lines}\n{INSERT}", 1)
    return text.rstrip("\n") + f"\n\n{lines}\n"


def lesson_count(text: str) -> int:
    active = text.split("## Retired", 1)[0]
    return len(KNOWN.findall(active))


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--threshold", type=int, default=3, help="distinct sources before a pattern is a lesson")
    parser.add_argument("--override-threshold", type=int, default=2, help="sources with a human override")
    parser.add_argument("--max-lessons", type=int, default=30, help="warn above this many active lessons")
    parser.add_argument("--write", action="store_true", help="add the candidates to lessons.md")
    parser.add_argument("--pr-body", type=Path, help="write a pull-request description for the candidates")
    args = parser.parse_args(argv)
    lessons = args.root / LEARNING / "lessons.md"
    text = lessons.read_text(encoding="utf-8") if lessons.is_file() else ""
    found = candidates(collect(args.root), known_patterns(text), args.threshold, args.override_threshold)
    for candidate in found:
        print(candidate.line())
    if args.write and found:
        text = add_lessons(text, found)
        lessons.write_text(text, encoding="utf-8")
    count = lesson_count(text)
    warning = ""
    if count > args.max_lessons:
        warning = (
            f"\n{count} active lessons exceed the limit of {args.max_lessons}. Every session reads this file: "
            "merge or retire lessons before adding more.\n"
        )
        print(warning.strip(), file=sys.stderr)
    if args.pr_body and found:
        args.pr_body.parent.mkdir(parents=True, exist_ok=True)
        body = [
            "The workflow saw these patterns repeatedly in reviews or in your overrides of agent decisions.",
            "Merging this pull request adopts them as lessons: every shaper, engineer, and reviewer reads",
            "`.claude/learning/lessons.md`. Edit or delete a line to refine or reject it; move a lesson to",
            "the Retired section to stop it being proposed again.",
            "",
            *(candidate.line() for candidate in found),
            warning,
        ]
        args.pr_body.write_text("\n".join(body).rstrip() + "\n", encoding="utf-8")
    print(f"{len(found)} new lesson(s); {count} active.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
