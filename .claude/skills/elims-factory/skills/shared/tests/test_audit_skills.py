"""Tests for the consolidated skill-structure audit."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_skills.py"


def load():
    spec = importlib.util.spec_from_file_location("audit_skills", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repository_skills_are_structurally_consistent() -> None:
    assert load().audit() == []
