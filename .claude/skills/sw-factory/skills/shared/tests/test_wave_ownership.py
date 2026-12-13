"""Tests for dependency-ready waves with exclusive ownership."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "flow.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("wave_flow", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


flow = load()


def graph(ownership: dict[str, set[str]]) -> object:
    return flow.PlanGraph(
        SimpleNamespace(),
        {"ISSUE-001": 1, "ISSUE-002": 2, "ISSUE-003": 3},
        {"ISSUE-001"},
        {"ISSUE-002": [], "ISSUE-003": []},
        ownership,
    )


STATES = {
    1: {"state": "OPEN", "labels": []},
    2: {"state": "OPEN", "labels": []},
    3: {"state": "OPEN", "labels": []},
}


def test_disjoint_ownership_can_share_a_wave() -> None:
    result = flow.eligible_wave(
        graph({"ISSUE-002": {"backend/app"}, "ISSUE-003": {"frontend/src"}}),
        STATES,
    )
    assert result == [2, 3]


def test_overlapping_ownership_is_serialized_deterministically() -> None:
    result = flow.eligible_wave(
        graph({"ISSUE-002": {"backend/app"}, "ISSUE-003": {"backend/app"}}),
        STATES,
    )
    assert result == [2]


def test_missing_ownership_fails_closed_to_one_leaf() -> None:
    assert flow.eligible_wave(graph({}), STATES) == [2]


def test_unknown_ownership_serializes_the_wave() -> None:
    result = flow.eligible_wave(
        graph({"ISSUE-002": {"unknown"}, "ISSUE-003": {"frontend/src"}}),
        STATES,
    )
    assert result == [2]
