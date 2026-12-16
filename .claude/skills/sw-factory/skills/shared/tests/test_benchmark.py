"""Tests for the metrics-only factory benchmark."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("benchmark", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


bench = load()


def run(issue: int, scope: str, cost: float, output: int, factors: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "issue": issue,
        "scope": scope,
        "change_factors": list(factors),
        "outcome": "ready-to-merge",
        "duration_s": 600,
        "finished": f"2026-12-0{issue % 9 + 1}T00:00:00Z",
        "chapters": [
            {
                "chapter": "ch05",
                "verdict": "implementation-complete",
                "output_tokens": output,
                "api_equivalent_cost_usd": cost,
                "uncached_input_tokens": 10,
                "cache_read_tokens": 100,
                "cache_creation_tokens": 5,
                "rounds_observed": 0,
                "ai_calls": {"skill:code-reviewer": 1},
            },
            {"chapter": "ch06", "verdict": "verified-and-agent-validated", "api_equivalent_cost_usd": 1.0},
            {"chapter": "ch07", "verdict": "documentation-complete", "api_equivalent_cost_usd": 0.5},
        ],
    }


def test_groups_and_measures() -> None:
    records = [run(1, "backend", 2.0, 100), run(2, "backend", 4.0, 300), run(3, "database", 1.0, 50, ("hardware",))]
    groups = bench.snapshot(records)["groups"]
    assert set(groups) == {"all", "backend", "hardware"}
    backend = groups["backend"]
    assert backend["accepted_leaves"] == 2
    assert backend["cost_per_accepted_leaf"] == 4.5
    assert backend["output_tokens"] == 200
    assert backend["first_pass_acceptance"] == 1.0
    assert backend["verification_completeness"] == 1.0
    assert backend["ai_calls_per_leaf"] == 1.0


def test_compare_claims_nothing_without_enough_leaves(tmp_path: Path) -> None:
    baseline = bench.snapshot([run(1, "backend", 2.0, 100)])
    candidate = bench.snapshot([run(2, "backend", 1.0, 50)])
    text = bench.compare(baseline, candidate, min_leaves=3)
    assert "Insufficient data" in text and "not claimed" in text
    assert "-50%" not in text


def test_compare_reports_changes_with_enough_leaves(tmp_path: Path) -> None:
    baseline = bench.snapshot([run(i, "backend", 2.0, 100) for i in range(1, 4)])
    candidate = bench.snapshot([run(i, "backend", 1.0, 100) for i in range(4, 7)])
    text = bench.compare(baseline, candidate, min_leaves=3)
    assert "| API-equivalent cost per accepted leaf (USD) | 3.5 | 2.5 | -29% |" in text


def test_cli_round_trip(tmp_path: Path) -> None:
    records = tmp_path / "records.json"
    records.write_text(json.dumps([run(1, "docs", 1.0, 10)]), encoding="utf-8")
    assert bench.main(["snapshot", "--records", str(records), "--output", str(tmp_path / "b.json")]) == 0
    assert (
        bench.main(["compare", str(tmp_path / "b.json"), str(tmp_path / "b.json"), "--output", str(tmp_path / "r.md")])
        == 0
    )
    assert "## docs" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_completeness_spans_resumed_runs_and_missing_rounds_are_unknown() -> None:
    first = run(1, "backend", 1.0, 10)
    first["outcome"] = "ch07: session-transient"
    first["chapters"] = first["chapters"][:2]
    resumed = run(1, "backend", 1.0, 10)
    resumed["finished"] = "2026-12-09T00:00:00Z"
    resumed["chapters"] = [{"chapter": "ch07", "verdict": "documentation-complete"}]
    summary = bench.summarize([first, resumed])
    assert summary["verification_completeness"] == 1.0
    assert summary["mean_rounds"] == 0.0  # only the chapter with recorded rounds counts
    no_rounds = bench.summarize([{"issue": 2, "outcome": "x", "chapters": [{"chapter": "ch05"}]}])
    assert no_rounds["mean_rounds"] is None
