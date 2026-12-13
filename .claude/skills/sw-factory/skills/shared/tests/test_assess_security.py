"""Tests for normalized passive-security evidence."""

from __future__ import annotations

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "assess_security.py"


def load():
    spec = importlib.util.spec_from_file_location("assess_security", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


security = load()
NOW = datetime(2026, 12, 4, 12, tzinfo=UTC)


def scanner(name: str, database: bool = False) -> dict:
    value = {"name": name, "status": "pass", "version": "1.0", "command": f"run {name}", "artifact": f"{name}.json"}
    if database:
        value["database_updated_at"] = "2026-12-03T12:00:00Z"
    return value


def receipt() -> dict:
    return {
        "policy_version": security.POLICY_VERSION,
        "workflow_profile": "critical",
        "factors": ["security"],
        "review_anchor": "tree",
        "changed_files": [".github/workflows/ci.yml", "uv.lock", "backend/Dockerfile"],
        "verifier": "security-review-session",
        "scanners": [
            scanner("gitleaks"),
            scanner("zizmor"),
            scanner("osv-scanner", True),
            scanner("trivy-filesystem", True),
            scanner("trivy-image", True),
        ],
        "exceptions": [],
        "active_scan": {"enabled": False},
        "limitations": [],
    }


def test_complete_passive_security_evidence_passes() -> None:
    result = security.assess(receipt(), now=NOW, expected_profile="critical", expected_anchor="tree")
    assert result.action == "pass"
    assert "zizmor" in result.required_scanners


def test_missing_surface_scanner_blocks() -> None:
    value = receipt()
    value["scanners"] = [item for item in value["scanners"] if item["name"] != "zizmor"]
    assert security.assess(value, now=NOW).action == "block"


def test_stale_database_and_expired_exception_block() -> None:
    value = receipt()
    value["scanners"][2]["database_updated_at"] = "2026-11-01T12:00:00Z"
    value["exceptions"] = [
        {"finding": "CVE-1", "owner": "security owner", "reason": "mitigated", "expires": "2026-12-03"}
    ]
    result = security.assess(value, now=NOW)
    assert result.action == "block"
    assert len(result.blockers) == 2


def test_active_scan_cannot_enter_passive_gate() -> None:
    value = receipt()
    value["active_scan"] = {"enabled": True, "target": "https://example.invalid"}
    assert security.assess(value, now=NOW).action == "block"
