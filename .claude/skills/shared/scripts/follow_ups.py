"""Collect non-blocking review findings and open them as GitHub follow-up issues.

Reviewers report follow-up findings (see ``rules/review-convergence.md``) in a
fenced block, one JSON object per line:

    ```elims-follow-up
    {"title": "Cache the instrument list", "type": "performance", "components": ["backend"],
     "finding": "...", "why_not_blocking": "...", "suggestion": "..."}
    ```

The AFK delivery runner reads these blocks from the session logs of a leaf and
opens one issue for each new follow-up, labelled ``follow-up``, its type, and
its areas. A follow-up issue is not authorized for implementation: it carries no
``rdy-to-implement`` and enters the normal workflow when a human triages it.

Interactive use (``--apply`` mutates GitHub; the delivery-gate guard asks first):

    uv run python .claude/skills/shared/scripts/follow_ups.py --from REPORT --repo OWNER/REPO --source 12
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

FOLLOW_UP_LABEL = "follow-up"
TYPES = frozenset({"bug", "refactor", "maintenance", "documentation", "security", "performance", "migration"})
BLOCK = re.compile(r"```elims-follow-up[^\n]*\n(.*?)```", re.DOTALL)


@dataclass(frozen=True)
class FollowUp:
    title: str
    finding: str
    why_not_blocking: str
    type: str = "maintenance"
    components: tuple[str, ...] = ()
    suggestion: str = ""
    reviewer: str = ""

    def key(self, source: str) -> str:
        normal = re.sub(r"\W+", " ", self.title.lower()).strip()
        return hashlib.sha256(f"{source}:{normal}".encode()).hexdigest()[:12]

    def labels(self) -> list[str]:
        areas = [f"area:{name.removeprefix('elims-')}" for name in self.components]
        return [FOLLOW_UP_LABEL, f"type:{self.type}", *areas]

    def body(self, source: str) -> str:
        reviewer = f" by {self.reviewer}" if self.reviewer else ""
        lines = [
            f"<!-- elims-follow-up: {self.key(source)} -->",
            f"Follow-up from {source}, reported{reviewer} as not blocking.",
            "",
            "## Finding",
            "",
            self.finding,
            "",
            "## Why it did not block",
            "",
            self.why_not_blocking,
        ]
        if self.suggestion:
            lines += ["", "## Suggested change", "", self.suggestion]
        lines += [
            "",
            "---",
            "Not authorized for implementation. Triage it: a small change can go into the next issue plan, "
            "and a larger one starts with `/idea-shaper`.",
        ]
        return "\n".join(lines) + "\n"


def parse_item(raw: Any) -> FollowUp | None:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()
    finding = str(raw.get("finding") or "").strip()
    if not title or not finding:
        return None
    kind = str(raw.get("type") or "maintenance").strip().removeprefix("type:")
    components = raw.get("components") or []
    if isinstance(components, str):
        components = [part.strip() for part in components.split(",")]
    return FollowUp(
        title=title[:100],
        finding=finding,
        why_not_blocking=str(raw.get("why_not_blocking") or "Reported as non-blocking.").strip(),
        type=kind if kind in TYPES else "maintenance",
        components=tuple(str(name).strip().strip("`") for name in components if str(name).strip()),
        suggestion=str(raw.get("suggestion") or "").strip(),
        reviewer=str(raw.get("reviewer") or "").strip(),
    )


def extract(text: str) -> list[FollowUp]:
    """Return the follow-ups of every ``elims-follow-up`` block in ``text``."""
    items: list[FollowUp] = []
    for block in BLOCK.findall(text):
        for line in block.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = parse_item(json.loads(line))
            except json.JSONDecodeError:
                continue
            if item:
                items.append(item)
    return items


def strings(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def extract_stream(stream: str) -> list[FollowUp]:
    """Return the follow-ups in a ``stream-json`` session log, subagent reports included."""
    items: list[FollowUp] = []
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            items.extend(extract(line))
            continue
        for text in strings(event):
            if "elims-follow-up" in text:
                items.extend(extract(text))
    return items


def unique(items: Iterable[FollowUp], source: str) -> list[FollowUp]:
    seen: dict[str, FollowUp] = {}
    for item in items:
        seen.setdefault(item.key(source), item)
    return list(seen.values())


Run = Callable[[list[str]], str]


@dataclass
class Filed:
    created: list[str] = field(default_factory=list)
    existing: list[str] = field(default_factory=list)


def file_issues(run: Run, repo: str, source: str, items: Iterable[FollowUp]) -> Filed:
    """Open one issue per new follow-up. ``run`` executes a ``gh`` command and raises on failure."""
    filed = Filed()
    items = unique(items, source)
    if not items:
        return filed
    create_label = ["gh", "label", "create", FOLLOW_UP_LABEL, "--repo", repo, "--color", "C5DEF5"]
    with contextlib.suppress(RuntimeError):  # the label already exists
        run([*create_label, "--description", "Non-blocking review finding to triage"])
    for item in items:
        marker = f"elims-follow-up: {item.key(source)}"
        search = ["gh", "issue", "list", "--repo", repo, "--state", "all", "--search", f'"{marker}" in:body']
        found = run([*search, "--json", "url", "--jq", ".[0].url // empty"]).strip()
        if found:
            filed.existing.append(found)
            continue
        create = ["gh", "issue", "create", "--repo", repo, "--title", item.title, "--body", item.body(source)]
        try:
            url = run([*create, *(arg for label in item.labels() for arg in ("--label", label))])
        except RuntimeError:
            url = run([*create, "--label", FOLLOW_UP_LABEL])  # a type or area label does not exist
        filed.created.append(url.strip().splitlines()[-1] if url.strip() else item.title)
    return filed


def summary(filed: Filed) -> str:
    if not filed.created and not filed.existing:
        return ""
    lines = ["Non-blocking review findings, opened as follow-up issues (not authorized for implementation):", ""]
    lines += [f"- {url}" for url in filed.created]
    lines += [f"- {url} (already open)" for url in filed.existing]
    return "\n".join(lines) + "\n"


def gh(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="sources", type=Path, action="append", required=True, help="report or log")
    parser.add_argument("--repo", required=True, help="OWNER/REPOSITORY")
    parser.add_argument("--source", required=True, help="issue number or text that the follow-ups come from")
    parser.add_argument("--apply", action="store_true", help="open the issues (default: show them)")
    args = parser.parse_args(argv)
    source = f"#{args.source}" if args.source.isdigit() else args.source
    items = unique((item for path in args.sources for item in extract_stream(path.read_text(encoding="utf-8"))), source)
    if not args.apply:
        for item in items:
            print(f"- {item.title} [{', '.join(item.labels())}]")
        print(f"{len(items)} follow-up(s). Add --apply to open them.")
        return 0
    print(summary(file_issues(gh, args.repo, source, items)) or "No follow-ups.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
