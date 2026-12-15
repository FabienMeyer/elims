"""Summarize how the ELIMS workflow itself performed over the last days.

The AFK delivery runner posts one ``elims-metrics`` comment per run on the leaf
issue (outcome, duration, follow-ups, and per chapter: model, verdict, duration,
turns, correction rounds, and tokens). This script reads those comments and the
workflow labels, and renders one Markdown report: outcomes, the chapters that
cost the most time and plan usage, blocked verdicts, transient stops (usage
limit, API error), the leaves in delivery, follow-ups, and lessons.

The ``ELIMS report`` workflow runs it every Monday and replaces the body of the
"ELIMS factory report" issue. It runs no Claude session.

    uv run python .claude/skills/sw-factory/skills/shared/scripts/factory_report.py --repo OWNER/REPO
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

MARKER = "<!-- elims-metrics -->"
REPORT_TITLE = "ELIMS factory report"
JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
LESSON = re.compile(r"<!-- pattern: [a-z0-9-]+ -->")

Gh = Callable[[list[str]], str]


def parse_comment(body: str) -> dict[str, Any] | None:
    if not body.startswith(MARKER):
        return None
    match = JSON_BLOCK.search(body)
    if not match:
        return None
    try:
        record = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None
    return record if isinstance(record, dict) else None


def collect(gh: Gh, repo: str, since: dt.date) -> list[dict[str, Any]]:
    query = f'repo:{repo} "elims-metrics" in:comments updated:>={since.isoformat()}'
    numbers = json.loads(
        gh(
            [
                "gh",
                "api",
                "-X",
                "GET",
                "search/issues",
                "-f",
                f"q={query}",
                "-f",
                "per_page=100",
                "--jq",
                "[.items[].number]",
            ]
        )
        or "[]"
    )
    records = []
    for number in numbers:
        bodies = json.loads(
            gh(["gh", "api", f"repos/{repo}/issues/{number}/comments", "--paginate", "--jq", "[.[].body]"]) or "[]"
        )
        for body in bodies:
            record = parse_comment(str(body))
            if record and str(record.get("finished", ""))[:10] >= since.isoformat():
                records.append(record)
    return records


def category(outcome: str) -> str:
    if outcome.startswith("ready-to-merge"):
        return "merged automatically"
    if outcome.startswith("ready-for-human-acceptance"):
        return "waiting for human acceptance"
    if "session-transient" in outcome:
        return "transient stop (retried later)"
    if outcome.startswith("error"):
        return "runner error"
    return "blocked"


def median(values: Iterable[float]) -> float:
    items = list(values)
    return statistics.median(items) if items else 0


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    outcomes = Counter(category(str(r.get("outcome", ""))) for r in records)
    blocked = Counter(str(r.get("outcome")) for r in records if category(str(r.get("outcome", ""))) == "blocked")
    chapters: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for chapter in record.get("chapters") or []:
            chapters[str(chapter.get("chapter"))].append(chapter)
    per_chapter = {}
    for key in sorted(chapters):
        runs = chapters[key]
        rounds = [int(c["rounds"]) for c in runs if "rounds" in c]
        per_chapter[key] = {
            "sessions": len(runs),
            "median_minutes": round(median(c.get("duration_s", 0) for c in runs) / 60, 1),
            "median_turns": median(c.get("turns", 0) for c in runs),
            "mean_rounds": round(statistics.mean(rounds), 1) if rounds else None,
            "output_tokens": sum(int(c.get("output_tokens", 0)) for c in runs),
            "input_tokens": sum(int(c.get("input_tokens", 0)) for c in runs),
            "cost_usd": round(sum(float(c.get("cost_usd", 0)) for c in runs), 2),
            # Prefer the models that really ran (forked skills included) over the requested chapter model.
            "models": sorted({str(name) for c in runs for name in (c.get("models") or [c.get("model", "default")])}),
        }
    return {
        "runs": len(records),
        "leaves": len({r.get("issue") for r in records}),
        "outcomes": dict(outcomes),
        "blocked": dict(blocked.most_common(5)),
        "median_run_minutes": round(median(r.get("duration_s", 0) for r in records) / 60, 1),
        "follow_ups_from_runs": sum(int(r.get("follow_ups", 0)) for r in records),
        "chapters": per_chapter,
    }


def render(summary: dict[str, Any], since: dt.date, extra: dict[str, int]) -> str:
    lines = [
        f"# {REPORT_TITLE}",
        "",
        f"Since {since.isoformat()}. Updated every Monday by `ELIMS report`; no Claude session runs for it.",
        "",
        "## Delivery runs",
        "",
        f"- {summary['runs']} run(s) on {summary['leaves']} leaf issue(s); "
        f"median run {summary['median_run_minutes']} min.",
    ]
    for name, count in sorted(summary["outcomes"].items()):
        lines.append(f"- {name}: {count}")
    if summary["blocked"]:
        lines += ["", "Most frequent blocking verdicts:", ""]
        lines += [f"- `{verdict}`: {count}" for verdict, count in summary["blocked"].items()]
    if summary["chapters"]:
        lines += [
            "",
            "## Chapters",
            "",
            "| Chapter | Sessions | Median min | Median turns | Mean rounds | Input tokens | Output tokens "
            "| Cost (USD) | Models |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
        for key, row in summary["chapters"].items():
            rounds = "n/a" if row["mean_rounds"] is None else row["mean_rounds"]
            lines.append(
                f"| {key} | {row['sessions']} | {row['median_minutes']} | {row['median_turns']} | {rounds} | "
                f"{row['input_tokens']:,} | {row['output_tokens']:,} | {row['cost_usd']:.2f} | "
                f"{', '.join(row['models'])} |"
            )
        costly = max(summary["chapters"].items(), key=lambda item: item[1]["output_tokens"])
        lines += ["", f"Most plan usage: **{costly[0]}**. Consider a smaller model there if its quality allows."]
    lines += [
        "",
        "## Delivery and learning",
        "",
        f"- Leaves in delivery (`rdy-to-implement`): {extra.get('in_delivery', 0)}",
        f"- Follow-up issues opened: {extra.get('follow_ups', summary['follow_ups_from_runs'])}",
        f"- Active workflow lessons: {extra.get('lessons', 0)}",
    ]
    return "\n".join(lines) + "\n"


def count(gh: Gh, repo: str, query: str) -> int:
    return int(
        gh(["gh", "api", "-X", "GET", "search/issues", "-f", f"q=repo:{repo} {query}", "--jq", ".total_count"]) or 0
    )


def lesson_count(root: Path) -> int:
    path = root / ".claude" / "learning" / "lessons.md"
    if not path.is_file():
        return 0
    return len(LESSON.findall(path.read_text(encoding="utf-8").split("## Retired", 1)[0]))


def publish(gh: Gh, repo: str, body_file: Path) -> str:
    """Replace the body of the report issue, creating it once."""
    found = gh(
        [
            "gh",
            "issue",
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--search",
            f'"{REPORT_TITLE}" in:title',
            "--json",
            "number,title",
            "--jq",
            f'.[] | select(.title == "{REPORT_TITLE}") | .number',
        ]
    ).strip()
    if found:
        number = found.splitlines()[0]
        gh(["gh", "issue", "edit", number, "--repo", repo, "--body-file", str(body_file)])
        return number
    return gh(["gh", "issue", "create", "--repo", repo, "--title", REPORT_TITLE, "--body-file", str(body_file)]).strip()


def run_gh(command: list[str]) -> str:
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True, help="OWNER/REPOSITORY")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--output", type=Path, default=Path("artifacts/factory-report.md"))
    parser.add_argument("--apply", action="store_true", help="replace the body of the report issue")
    args = parser.parse_args(argv)
    since = dt.datetime.now(dt.UTC).date() - dt.timedelta(days=args.days)
    records = collect(run_gh, args.repo, since)
    extra = {
        "in_delivery": count(run_gh, args.repo, "is:open label:rdy-to-implement"),
        "follow_ups": count(run_gh, args.repo, f"label:follow-up created:>={since.isoformat()}"),
        "lessons": lesson_count(args.root),
    }
    report = render(aggregate(records), since, extra)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    if args.apply:
        print(f"Report issue: {publish(run_gh, args.repo, args.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
