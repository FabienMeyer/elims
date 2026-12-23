"""Tests for the weekly factory report."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "factory_report.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("factory_report_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


report = load()


def comment(record: dict[str, object]) -> str:
    return f"{report.MARKER}\n<details><summary>x</summary>\n\n```json\n{json.dumps(record)}\n```\n\n</details>\n"


RECORDS = [
    {
        "issue": 7,
        "outcome": "ready-to-merge (policy permits human-acceptance waiver)",
        "duration_s": 1200,
        "follow_ups": 2,
        "finished": "2026-12-07T10:00:00Z",
        "chapters": [
            {"chapter": "ch05", "model": "opus", "duration_s": 600, "turns": 40, "rounds": 2, "output_tokens": 9000},
            {
                "chapter": "ch07",
                "model": "sonnet",
                "duration_s": 120,
                "turns": 10,
                "output_tokens": 1000,
                "cost_usd": 0.5,
                "models": {"claude-haiku-5-5": {}, "claude-sonnet-5-5": {}},
            },
        ],
    },
    {
        "issue": 8,
        "outcome": "ch06: verification-confidence-blocked",
        "duration_s": 1800,
        "finished": "2026-12-07T12:00:00Z",
        "chapters": [{"chapter": "ch05", "model": "opus", "duration_s": 900, "turns": 60, "rounds": 4}],
    },
    {"issue": 9, "outcome": "ch05: session-transient", "duration_s": 60, "finished": "2026-12-08T00:00:00Z"},
]


def test_parse_comment_ignores_other_comments() -> None:
    assert report.parse_comment(comment(RECORDS[0]))["issue"] == 7
    assert report.parse_comment("Looks good") is None
    assert report.parse_comment(report.MARKER + "\n```json\nnot json\n```") is None


def test_aggregate_and_render() -> None:
    summary = report.aggregate(RECORDS)
    assert summary["outcomes"] == {
        "merged automatically": 1,
        "blocked": 1,
        "transient stop (retried later)": 1,
    }
    assert summary["blocked"] == {"ch06: verification-confidence-blocked": 1}
    assert summary["chapters"]["ch05"]["mean_rounds"] == 3
    assert summary["chapters"]["ch05"]["median_minutes"] == 12.5
    text = report.render(summary, dt.date(2026, 12, 1), {"in_delivery": 2, "follow_ups": 3, "lessons": 4})
    # Output tokens alone would pick ch05 too; the weighted proxy is used because ch05 reported no cost.
    assert "Most plan usage: **ch05** (by price-weighted tokens" in text
    assert "| ch07 | 1 | 2.0 | 10 | n/a |" in text
    assert "| 0.50 | 0 | n/a | claude-haiku-5-5, claude-sonnet-5-5 |" in text
    assert summary["chapters"]["ch05"]["models"] == ["opus"]
    assert summary["chapters"]["ch05"]["api_equivalent_cost_usd"] is None
    assert summary["accepted_leaves"] == 1
    assert summary["first_pass_acceptance"] == 0.0
    assert summary["cost_per_accepted_leaf"] is None
    assert "per accepted leaf: unknown USD" in text
    assert "(`rdy-to-implement`): 2" in text


def test_collect_reads_metrics_comments_since_the_date() -> None:
    old = {**RECORDS[0], "finished": "2026-11-01T00:00:00Z"}

    def gh(command: list[str]) -> str:
        if "search/issues" in command:
            return "[7]"
        return json.dumps([comment(RECORDS[0]), "unrelated", comment(old)])

    records = report.collect(gh, "o/r", dt.date(2026, 12, 1))
    assert [r["finished"] for r in records] == ["2026-12-07T10:00:00Z"]


def test_publish_replaces_the_existing_issue(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    body = tmp_path / "body.md"
    body.write_text("report", encoding="utf-8")

    def gh(command: list[str]) -> str:
        calls.append(command)
        return "42\n" if command[:3] == ["gh", "issue", "list"] else ""

    assert report.publish(gh, "o/r", body) == "42"
    assert calls[-1][:4] == ["gh", "issue", "edit", "42"]


def test_cost_ranks_chapters_and_old_records_still_aggregate() -> None:
    records = [
        {
            "issue": 1,
            "outcome": "ready-to-merge",
            "finished": "2026-12-08T00:00:00Z",
            "chapters": [
                # Schema 1 record: input_tokens includes cache writes, cost_usd from Part A.
                {"chapter": "ch05", "input_tokens": 100, "cached_tokens": 1000, "output_tokens": 9000, "cost_usd": 1.0},
                {
                    "chapter": "ch06",
                    "uncached_input_tokens": 50,
                    "cache_creation_tokens": 10,
                    "cache_read_tokens": 500,
                    "output_tokens": 100,
                    "api_equivalent_cost_usd": 3.0,
                    "ai_calls": {"skill:technical-verifier": 1},
                    "effort": "low",
                    "rounds_observed": 0,
                },
            ],
        },
        {
            "issue": 2,
            "outcome": "ch05: implementation-blocked",
            "finished": "2026-12-08T01:00:00Z",
            "chapters": [
                {"chapter": "ch05", "output_tokens": 1, "api_equivalent_cost_usd": 0.0},
            ],
        },
    ]
    summary = report.aggregate(records)
    assert summary["chapters"]["ch05"]["cache_read_tokens"] == 1000
    assert summary["chapters"]["ch05"]["api_equivalent_cost_usd"] == 1.0
    assert summary["api_equivalent_cost_usd"] == 4.0
    assert summary["cost_per_accepted_leaf"] == 4.0
    assert summary["first_pass_acceptance"] == 0.5
    text = report.render(summary, dt.date(2026, 12, 1), {})
    # ch05 has far more output tokens, but ch06 cost more.
    assert "Most plan usage: **ch06** (by API-equivalent cost)" in text
    assert "| 3.00 | 1 | low |" in text


def test_reported_zero_cost_is_not_unknown() -> None:
    zero = report.aggregate(
        [{"issue": 3, "outcome": "x", "chapters": [{"chapter": "ch07", "api_equivalent_cost_usd": 0.0}]}]
    )
    unknown = report.aggregate([{"issue": 3, "outcome": "x", "chapters": [{"chapter": "ch07"}]}])
    assert zero["api_equivalent_cost_usd"] == 0.0
    assert unknown["api_equivalent_cost_usd"] is None


def test_collect_pages_through_the_search_and_requires_is_issue() -> None:
    searches: list[list[str]] = []

    def gh(command: list[str]) -> str:
        if "search/issues" in command:
            searches.append(command)
            page = int(next(a for a in command if a.startswith("page=")).split("=")[1])
            return json.dumps(list(range(100)) if page == 1 else [100])
        return "[]"

    report.collect(gh, "o/r", dt.date(2026, 12, 1))
    assert len(searches) == 2
    assert all("is:issue" in next(a for a in s if a.startswith("q=")) for s in searches)


def test_weekly_run_path_dry_run(tmp_path, monkeypatch):
    base = {"run": "123", "issue": 7, "finished": "2099-01-01T00:00:00Z"}
    first = {
        **base,
        "outcome": "chapter-complete",
        "chapters": [{"chapter": "ch05", "duration_s": 90, "rounds": 4, "rounds_observed": 0}],
    }
    second = {
        **base,
        "finished": "2099-01-01T00:03:00Z",
        "outcome": "human-accepted",
        "chapters": [{"chapter": "ch06", "duration_s": 30, "rounds": 2}],
    }

    def gh(command):
        assert "-X" not in command or "GET" in command
        if "search/issues" in command:
            return "0" if ".total_count" in command else "[7]"
        assert "--paginate" in command
        return json.dumps([comment(second), comment(first)])

    monkeypatch.setattr(report, "run_gh", gh)
    output = tmp_path / "weekly.md"
    assert report.main(["--repo", "o/r", "--root", str(tmp_path), "--output", str(output)]) == 0
    text = output.read_text()
    assert "Critical path" in text and "Correction loops" in text and "Human interventions" in text
    assert "| #7 / 123 | ch05 → ch06 | 120s | ch05 90s, ch06 30s | 2 | ch06 human-accepted |" in text


def test_missing_rounds_and_pending_are_not_completed_actions():
    record = {
        "issue": 8,
        "run": "local",
        "outcome": "ready-for-human-acceptance",
        "chapters": [{"chapter": "ch08", "rounds": None}],
    }
    text = report.render(report.aggregate([record, record]), dt.date(2026, 12, 1), {})
    assert text.count("| ch08 | unknown | ch08 unknown | unknown | ch08 acceptance pending |") == 2
    assert "none recorded" in report.render(report.aggregate(RECORDS), dt.date(2026, 12, 1), {})


def test_partial_path_keeps_attempts_and_separates_issues():
    record = {
        "issue": 7,
        "run": 123,
        "outcome": "chapter-complete",
        "chapters": [{"chapter": "ch05", "duration_s": 20, "rounds": 1}],
    }
    retry = {
        **record,
        "outcome": "ch06: verification-confidence-escalate",
        "chapters": [{"chapter": "ch06", "duration_s": None}],
    }
    summary = report.aggregate([record, retry, {**record, "issue": 8}])
    assert summary["runs"] == 2
    path = summary["paths"][0]
    assert path["time"] == "20s (partial)" and path["loops"] == "1 (partial)"
    assert path["human"] == "ch06 decision requested"
