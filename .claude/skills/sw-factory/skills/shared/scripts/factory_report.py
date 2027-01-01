"""Summarize how the ELIMS workflow itself performed over the last days.

The AFK delivery runner posts an ``elims-metrics`` comment per publication on the leaf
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import redact
import usage_metrics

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
    # The search API now requires is:issue or is:pull-request; metrics comments live on leaf issues.
    query = f'repo:{repo} is:issue "elims-metrics" in:comments updated:>={since.isoformat()}'
    numbers: list[int] = []
    # The search API returns at most 100 items per page and 1,000 in all.
    for page in range(1, 11):
        found = json.loads(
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
                    "-f",
                    f"page={page}",
                    "--jq",
                    "[.items[].number]",
                ]
            )
            or "[]"
        )
        numbers += found
        if len(found) < 100:
            break
    else:
        print("warning: more than 1,000 issues have metrics; shorten the window", file=sys.stderr)
    records = []
    for number in numbers:
        bodies = json.loads(
            gh(
                [
                    "gh",
                    "api",
                    f"repos/{repo}/issues/{number}/comments",
                    "--paginate",
                    "--slurp",
                    "--jq",
                    "[.[][] | .body]",
                ]
            )
            or "[]"
        )
        for body in bodies:
            record = parse_comment(str(body))
            if record and str(record.get("finished", ""))[:10] >= since.isoformat():
                records.append(record)
    return records


def accepted(outcome: str) -> bool:
    """A leaf counts as accepted when it merged under the policy waiver or a human accepted it."""
    return outcome.startswith("ready-to-merge") or "human-accepted" in outcome


def category(outcome: str) -> str:
    if (decision := _intervention(outcome)).startswith("human-"):
        return decision
    if outcome == "chapter-complete":
        return "chapter complete"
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


def _cost(runs: list[dict[str, Any]]) -> tuple[float | None, int]:
    """Sum the reported API-equivalent cost; ``None`` when no run reported one (unknown, not zero)."""
    costs = [r["api_equivalent_cost_usd"] for r in runs if r.get("api_equivalent_cost_usd") is not None]
    return (round(sum(costs), 2) if costs else None), len(costs)


def _number(value: Any) -> str:
    return str(value) if re.fullmatch(r"[0-9]{1,20}", str(value)) else "unknown"


def _chapter_name(value: Any) -> str:
    return str(value) if re.fullmatch(r"ch[0-9]{2}", str(value)) else "unknown"


def _intervention(outcome: str) -> str:
    decision = re.search(r"\bhuman-(?:accepted|blocked|rejected)\b", outcome)
    if decision:
        return decision.group()
    if outcome.startswith("ready-for-human-acceptance"):
        return "acceptance pending"
    if "verification-confidence-escalate" in outcome:
        return "decision requested"
    return ""


def _runs(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Join sequential publication jobs only when both GitHub identifiers are known."""
    grouped: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for index, record in enumerate(sorted(records, key=lambda r: str(r.get("finished", ""))), 1):
        issue = _number(record.get("issue"))
        run = _number(record.get("run"))
        grouped[issue, run, index if "unknown" in (issue, run) else 0].append(record)
    runs = []
    for (issue, run, index), parts in grouped.items():
        chapters = []
        interventions = []
        for part in parts:
            steps = part.get("chapters") or []
            chapters.extend(steps)
            for step in steps:
                action = _intervention(str(step.get("verdict", "")))
                if action:
                    interventions.append(f"{_chapter_name(step.get('chapter'))} {action}")
            action = _intervention(str(part.get("outcome", "")))
            if action:
                where = _chapter_name(steps[-1].get("chapter")) if steps else "run"
                interventions.append(f"{where} {action}")
        runs.append(
            {
                **parts[-1],
                "chapters": chapters,
                "label": f"#{issue} / {run}" if not index else f"#{issue} / record {index}",
                "interventions": list(dict.fromkeys(interventions)),
                "duration_s": sum(int(p.get("duration_s") or 0) for p in parts),
                "follow_ups": sum(int(p.get("follow_ups") or 0) for p in parts),
            }
        )
    return runs


def _path(record: dict[str, Any]) -> dict[str, str]:
    steps = record["chapters"]
    names = [_chapter_name(step.get("chapter")) for step in steps]
    times = [_number(step.get("duration_s")) for step in steps]
    loops = [
        _number(step.get("rounds_observed") if step.get("rounds_observed") is not None else step.get("rounds"))
        for step in steps
    ]

    def total(values: list[str], unit: str = "") -> str:
        known = [int(value) for value in values if value != "unknown"]
        if not known:
            return "unknown"
        return f"{sum(known)}{unit}" + (" (partial)" if len(known) != len(values) else "")

    return {
        "run": record["label"],
        "path": " → ".join(names) or "unknown",
        "time": total(times, "s"),
        "chapters": ", ".join(
            f"{key} {value}" + ("s" if value != "unknown" else "") for key, value in zip(names, times, strict=True)
        )
        or "unknown",
        "loops": total(loops),
        "human": ", ".join(record["interventions"]) or "none recorded",
    }


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    records = _runs(records)
    outcomes = Counter(category(str(r.get("outcome", ""))) for r in records)
    blocked = Counter(str(r.get("outcome")) for r in records if category(str(r.get("outcome", ""))) == "blocked")
    chapters: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        for chapter in record.get("chapters") or []:
            chapters[str(chapter.get("chapter"))].append(usage_metrics.normalized(chapter))
    per_chapter = {}
    for key in sorted(chapters):
        runs = chapters[key]
        rounds = [int(c["rounds"]) for c in runs if c.get("rounds") is not None]
        observed = [int(c["rounds_observed"]) for c in runs if c.get("rounds_observed") is not None]
        cost, priced = _cost(runs)
        per_chapter[key] = {
            "sessions": len(runs),
            "median_minutes": round(median(c["duration_s"] for c in runs if c.get("duration_s") is not None) / 60, 1),
            "median_turns": median(c.get("turns", 0) for c in runs),
            "mean_rounds": round(statistics.mean(rounds), 1) if rounds else None,
            "mean_rounds_observed": round(statistics.mean(observed), 1) if observed else None,
            "retries": sum(1 for c in runs if int(c.get("attempt") or 1) > 1),
            "uncached_input_tokens": sum(int(c.get("uncached_input_tokens", 0)) for c in runs),
            "cache_creation_tokens": sum(int(c.get("cache_creation_tokens", 0)) for c in runs),
            "cache_read_tokens": sum(int(c.get("cache_read_tokens", 0)) for c in runs),
            "output_tokens": sum(int(c.get("output_tokens", 0)) for c in runs),
            # Schema 1 total, kept for readers of older reports.
            "input_tokens": sum(
                int(c.get("uncached_input_tokens", 0)) + int(c.get("cache_creation_tokens", 0)) for c in runs
            ),
            "weighted_tokens": round(sum(usage_metrics.weighted_tokens(c) for c in runs)),
            "api_equivalent_cost_usd": cost,
            "priced_sessions": priced,
            "ai_calls": sum(sum((c.get("ai_calls") or {}).values()) for c in runs),
            "efforts": sorted({str(c["effort"]) for c in runs if "effort" in c}),
            # Prefer the models that really ran (forked skills included) over the requested chapter model.
            "models": sorted({str(name) for c in runs for name in (c.get("models") or [c.get("model", "default")])}),
        }
    leaves: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for record in sorted(records, key=lambda r: str(r.get("finished", ""))):
        leaves[record.get("issue")].append(record)
    accepted_leaves = [
        issue for issue, runs in leaves.items() if any(accepted(str(r.get("outcome", ""))) for r in runs)
    ]
    first_pass = [
        issue
        for issue, runs in leaves.items()
        if accepted(str(runs[0].get("outcome", "")))
        and all(int(c.get("rounds_observed", c.get("rounds", 0)) or 0) == 0 for c in runs[0].get("chapters") or [])
    ]
    all_chapters = [usage_metrics.normalized(c) for r in records for c in r.get("chapters") or []]
    total_cost, priced = _cost(all_chapters)
    return {
        "runs": len(records),
        "paths": [_path(r) for r in records],
        "leaves": len(leaves),
        "outcomes": dict(outcomes),
        "blocked": dict(blocked.most_common(5)),
        "median_run_minutes": round(median(r.get("duration_s", 0) for r in records) / 60, 1),
        "follow_ups_from_runs": sum(int(r.get("follow_ups", 0)) for r in records),
        "accepted_leaves": len(accepted_leaves),
        "first_pass_acceptance": round(len(first_pass) / len(leaves), 2) if leaves else None,
        "api_equivalent_cost_usd": total_cost,
        "cost_coverage": f"{priced}/{len(all_chapters)}",
        # Every run counts, failed ones included: they are part of what an accepted leaf cost.
        "cost_per_accepted_leaf": round(total_cost / len(accepted_leaves), 2)
        if total_cost is not None and accepted_leaves and priced == len(all_chapters)
        else None,
        "billing": sorted({str(r.get("billing", "unknown")) for r in records}),
        "chapters": per_chapter,
    }


def _money(value: float | None) -> str:
    return "unknown" if value is None else f"{value:.2f}"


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
    first_pass = summary.get("first_pass_acceptance")
    lines += [
        f"- Accepted leaves: {summary.get('accepted_leaves', 0)}; first-pass acceptance: "
        f"{'n/a' if first_pass is None else f'{first_pass:.0%}'}.",
        f"- API-equivalent cost: {_money(summary.get('api_equivalent_cost_usd'))} USD "
        f"(sessions with a reported cost: {summary.get('cost_coverage', '0/0')}); "
        f"per accepted leaf: {_money(summary.get('cost_per_accepted_leaf'))} USD.",
        f"- Billing: {', '.join(summary.get('billing') or ['unknown'])}. On a subscription the API-equivalent "
        "cost measures plan consumption; nobody is billed that amount.",
    ]
    if summary["blocked"]:
        lines += ["", "Most frequent blocking verdicts:", ""]
        lines += [f"- `{verdict}`: {count}" for verdict, count in summary["blocked"].items()]
    if summary.get("paths"):
        lines += [
            "",
            "## Recorded delivery paths",
            "",
            "The critical path follows sequential chapter sessions. Partial totals exclude missing values.",
            "",
            "| Issue / run | Critical path | Session time | Time per chapter | "
            "Correction loops | Human interventions |",
            "| --- | --- | ---: | --- | ---: | --- |",
        ]
        for row in summary["paths"]:
            lines.append(
                f"| {row['run']} | {row['path']} | {row['time']} | "
                f"{row['chapters']} | {row['loops']} | {row['human']} |"
            )
    if summary["chapters"]:
        lines += [
            "",
            "## Chapters",
            "",
            "| Chapter | Sessions | Median min | Median turns | Mean rounds | Uncached input | Cache write "
            "| Cache read | Output | Cost (USD) | AI calls | Effort | Models |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
        ]
        for key, row in summary["chapters"].items():
            rounds = "n/a" if row["mean_rounds"] is None else row["mean_rounds"]
            lines.append(
                f"| {key} | {row['sessions']} | {row['median_minutes']} | {row['median_turns']} | {rounds} | "
                f"{row['uncached_input_tokens']:,} | {row['cache_creation_tokens']:,} | {row['cache_read_tokens']:,} | "
                f"{row['output_tokens']:,} | {_money(row['api_equivalent_cost_usd'])} | {row['ai_calls']} | "
                f"{', '.join(row['efforts']) or 'n/a'} | {', '.join(row['models'])} |"
            )
        priced = all(row["priced_sessions"] == row["sessions"] for row in summary["chapters"].values())
        if priced:
            costly = max(summary["chapters"].items(), key=lambda item: item[1]["api_equivalent_cost_usd"] or 0)
            basis = "API-equivalent cost"
        else:
            costly = max(summary["chapters"].items(), key=lambda item: item[1]["weighted_tokens"])
            basis = "price-weighted tokens, because some sessions reported no cost"
        lines += [
            "",
            f"Most plan usage: **{costly[0]}** (by {basis}). Consider a smaller model or effort there if "
            "its quality allows.",
        ]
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


@redact.safe_cli
def main(argv: list[str] | None = None) -> int:
    parser = redact.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.allow_abbrev = False
    parser.add_argument("--repo", required=True, help="OWNER/REPOSITORY")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--output", type=Path, default=Path("artifacts/factory-report.md"))
    parser.add_argument("--apply", action="store_true", help="replace the body of the report issue")
    args = parser.parse_args(argv)
    since = dt.datetime.now(dt.UTC).date() - dt.timedelta(days=args.days)
    records = collect(run_gh, args.repo, since)
    extra = {
        "in_delivery": count(run_gh, args.repo, "is:issue is:open label:rdy-to-implement"),
        "follow_ups": count(run_gh, args.repo, f"is:issue label:follow-up created:>={since.isoformat()}"),
        "lessons": lesson_count(args.root),
    }
    report = redact.text(render(aggregate(records), since, extra))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)
    if args.apply:
        print(redact.text(f"Report issue: {publish(run_gh, args.repo, args.output)}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
