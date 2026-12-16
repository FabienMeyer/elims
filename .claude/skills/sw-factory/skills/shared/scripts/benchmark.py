"""Compare factory runs before and after an optimization, from recorded metrics only.

The benchmark never runs a Claude session. It reads the ``elims-metrics``
records that the AFK runners post (or saved snapshots of them), groups them by
leaf kind, and compares a baseline window with a candidate window:

    benchmark.py snapshot --repo OWNER/REPO --since 2026-12-01 --until 2026-12-15 --output baseline.json
    benchmark.py snapshot --repo OWNER/REPO --since 2026-12-16 --output candidate.json
    benchmark.py compare baseline.json candidate.json --output artifacts/benchmark.md

Groups: ``hardware`` (any leaf with the hardware factor), else the leaf scope
from its title (``backend``, ``frontend``, ``database``, ``docs``, ...), plus
``all``. A group with fewer than ``--min-leaves`` accepted leaves in either
window is marked as insufficient data, and the report never states a saving
for it. Older records without a scope count only in ``all``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import factory_report
import usage_metrics

SUCCESS = {"ch05": "implementation-complete", "ch06": "verified-and-agent-validated", "ch07": "documentation-complete"}
MEASURES = (
    ("uncached_input_tokens", "Uncached input tokens per leaf"),
    ("cache_read_tokens", "Cache-read tokens per leaf"),
    ("cache_creation_tokens", "Cache-write tokens per leaf"),
    ("output_tokens", "Output tokens per leaf"),
    ("cost_per_accepted_leaf", "API-equivalent cost per accepted leaf (USD)"),
    ("median_run_minutes", "Median run duration (min)"),
    ("ai_calls_per_leaf", "AI calls (skills and subagents) per leaf"),
    ("mean_rounds", "Mean correction rounds per chapter"),
    ("first_pass_acceptance", "First-pass acceptance"),
    ("verification_completeness", "Verification completeness"),
)


def group_of(record: dict[str, Any]) -> str:
    if "hardware" in (record.get("change_factors") or []):
        return "hardware"
    return str(record.get("scope") or "unknown")


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the benchmark measures of one group of run records."""
    chapters = [usage_metrics.normalized(c) for r in records for c in r.get("chapters") or []]
    summary = factory_report.aggregate(records)
    leaves = max(summary["leaves"], 1)
    # Only chapters that recorded rounds count; a missing value is unknown, not zero.
    rounds = [
        int(c["rounds_observed"] if "rounds_observed" in c else c["rounds"])
        for c in chapters
        if c.get("chapter") in SUCCESS and ("rounds_observed" in c or "rounds" in c)
    ]
    by_leaf: dict[Any, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_leaf[record.get("issue")].append(record)
    accepted = [
        runs for runs in by_leaf.values() if any(factory_report.accepted(str(r.get("outcome", ""))) for r in runs)
    ]
    # Judge each accepted leaf across all of its runs: a resumed run records only the chapters it re-ran.
    verified = [
        runs
        for runs in accepted
        if all(
            any(c.get("chapter") == key and c.get("verdict") == verdict for r in runs for c in r.get("chapters") or [])
            for key, verdict in SUCCESS.items()
            if key != "ch05"
        )
    ]
    return {
        "runs": len(records),
        "leaves": summary["leaves"],
        "accepted_leaves": summary["accepted_leaves"],
        "uncached_input_tokens": round(sum(c["uncached_input_tokens"] for c in chapters) / leaves),
        "cache_read_tokens": round(sum(c["cache_read_tokens"] for c in chapters) / leaves),
        "cache_creation_tokens": round(sum(c["cache_creation_tokens"] for c in chapters) / leaves),
        "output_tokens": round(sum(int(c.get("output_tokens") or 0) for c in chapters) / leaves),
        "cost_per_accepted_leaf": summary["cost_per_accepted_leaf"],
        "cost_coverage": summary["cost_coverage"],
        "median_run_minutes": summary["median_run_minutes"],
        "ai_calls_per_leaf": round(sum(sum((c.get("ai_calls") or {}).values()) for c in chapters) / leaves, 1)
        if any("ai_calls" in c for c in chapters)
        else None,
        "mean_rounds": round(statistics.mean(rounds), 2) if rounds else None,
        "first_pass_acceptance": summary["first_pass_acceptance"],
        # Accepted leaves whose Chapter 6 and 7 both recorded their success verdict.
        "verification_completeness": round(len(verified) / len(accepted), 2) if accepted else None,
    }


def snapshot(records: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[group_of(record)].append(record)
    result = {"all": summarize(records)}
    result |= {name: summarize(items) for name, items in sorted(groups.items())}
    return {"records": records, "groups": result}


def _delta(before: Any, after: Any) -> str:
    if not isinstance(before, int | float) or not isinstance(after, int | float):
        return "n/a"
    if before == 0:
        return "n/a" if after == 0 else "new"
    return f"{(after - before) / before:+.0%}"


def compare(baseline: dict[str, Any], candidate: dict[str, Any], min_leaves: int) -> str:
    lines = [
        "# Factory benchmark",
        "",
        "Measured from recorded `elims-metrics`; no session was run for this report.",
        "",
    ]
    for name in sorted(set(baseline["groups"]) | set(candidate["groups"]), key=lambda n: (n != "all", n)):
        before, after = baseline["groups"].get(name), candidate["groups"].get(name)
        lines += [f"## {name}", ""]
        if not before or not after:
            lines += ["Only one window has runs in this group.", ""]
            continue
        enough = min(before["accepted_leaves"], after["accepted_leaves"]) >= min_leaves
        lines.append(
            f"Baseline: {before['runs']} run(s), {before['accepted_leaves']} accepted leaf(s), cost data "
            f"{before['cost_coverage']}. Candidate: {after['runs']} run(s), {after['accepted_leaves']} accepted "
            f"leaf(s), cost data {after['cost_coverage']}."
        )
        if not enough:
            lines.append(
                f"Insufficient data: fewer than {min_leaves} accepted leaves in a window. No change is claimed."
            )
        lines += ["", "| Measure | Baseline | Candidate | Change |", "| --- | ---: | ---: | ---: |"]
        for key, label in MEASURES:
            change = _delta(before.get(key), after.get(key)) if enough else "not claimed"
            lines.append(f"| {label} | {before.get(key, 'n/a')} | {after.get(key, 'n/a')} | {change} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    snap = sub.add_parser("snapshot")
    source = snap.add_mutually_exclusive_group(required=True)
    source.add_argument("--repo", help="read elims-metrics comments from GitHub")
    source.add_argument("--records", type=Path, help="a JSON list of run records")
    snap.add_argument("--since", type=dt.date.fromisoformat, default=dt.date(2026, 1, 1))
    snap.add_argument("--until", type=dt.date.fromisoformat)
    snap.add_argument("--output", type=Path, required=True)
    cmp = sub.add_parser("compare")
    cmp.add_argument("baseline", type=Path)
    cmp.add_argument("candidate", type=Path)
    cmp.add_argument("--min-leaves", type=int, default=3)
    cmp.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command == "snapshot":
        if args.repo:
            records = factory_report.collect(factory_report.run_gh, args.repo, args.since)
        else:
            records = json.loads(args.records.read_text(encoding="utf-8"))
        if args.until:
            records = [r for r in records if str(r.get("finished", ""))[:10] <= args.until.isoformat()]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(snapshot(records), indent=2), encoding="utf-8")
        print(json.dumps(snapshot(records)["groups"], indent=2))
        return 0
    report = compare(
        json.loads(args.baseline.read_text(encoding="utf-8")),
        json.loads(args.candidate.read_text(encoding="utf-8")),
        args.min_leaves,
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
