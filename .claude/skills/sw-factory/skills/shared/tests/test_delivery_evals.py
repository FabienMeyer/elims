"""Tests for planted delivery safety evaluations."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "delivery_evals.py"
CASES = Path(__file__).resolve().parents[6] / ".claude" / "evals" / "delivery" / "safety-cases.json"


def load():
    spec = importlib.util.spec_from_file_location("delivery_evals", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_all_planted_delivery_failures_are_detected() -> None:
    results = load().run(CASES)
    assert len(results) >= 4
    assert all(result.passed for result in results)
