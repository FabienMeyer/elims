"""The planted autonomy cases must all pass."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
SCRIPT = ROOT / ".claude" / "skills" / "elims-factory" / "skills" / "shared" / "scripts" / "autonomy_audit.py"


def test_all_planted_autonomy_cases_pass() -> None:
    spec = importlib.util.spec_from_file_location("autonomy_audit_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    total, failures = module.run_evals(ROOT / ".claude" / "evals" / "autonomy" / "cases.json")
    assert total >= 16
    assert failures == []
