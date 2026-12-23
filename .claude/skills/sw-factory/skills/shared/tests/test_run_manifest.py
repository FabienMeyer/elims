"""Tests for append-only AFK delivery recovery manifests."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_manifest.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_manifest", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


manifest = load()
IDENTITY = {"issue": 7, "branch": "feat/7-x", "artifacts": {"a.md": "abc"}}


def test_manifest_records_events_and_derives_snapshot(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.start_chapter("ch05", 3)
    run.complete_operation("status:implementation")
    run.complete_chapter("ch05", "head-1", "ch05-report.md")
    state = run.snapshot()
    assert state["completed_chapters"] == ["ch05"]
    assert state["attempts"] == {"ch05": 1}
    assert state["last_head"] == "head-1"
    assert state["completed_operations"] == ["ch05:1:status:implementation"]
    assert len((tmp_path / "events.jsonl").read_text().splitlines()) == 4
    assert json.loads((tmp_path / "run-manifest.json").read_text())["event_count"] == 4


def test_resume_requires_same_identity_and_head(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.start_chapter("ch05", 2)
    run.complete_chapter("ch05", "head-1", "report.md")
    resumed = manifest.RunManifest.open(tmp_path, IDENTITY)
    resumed.assert_resumable("head-1")
    with pytest.raises(manifest.ManifestError, match="identity changed"):
        manifest.RunManifest.open(tmp_path, {**IDENTITY, "branch": "feat/7-other"})
    with pytest.raises(manifest.ManifestError, match="candidate head changed"):
        resumed.assert_resumable("head-2")


def test_retry_budget_is_enforced(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.start_chapter("ch05", 1)
    with pytest.raises(manifest.ManifestError, match="retry budget"):
        run.start_chapter("ch05", 1, retry_id="new")


def test_blocked_run_needs_human_resolution(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.start_chapter("ch05", 3)
    run.block_chapter("ch05", "implementation-blocked")
    with pytest.raises(manifest.ManifestError, match="human resolution"):
        run.assert_resumable("head")
    with pytest.raises(manifest.ManifestError, match="identity and reason"):
        run.resolve_blocker("", "fixed")
    run.resolve_blocker("Release owner", "external dependency was corrected")
    run.assert_resumable("head")
    assert run.snapshot()["blocker"] is None


def test_resolution_cli_loads_existing_manifest(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.block_chapter("ch05", "implementation-blocked")
    assert (
        manifest.main(["resolve", "--directory", str(tmp_path), "--by", "Owner", "--reason", "reviewed and corrected"])
        == 0
    )
    assert manifest.RunManifest.load(tmp_path).snapshot()["blocker"] is None


def test_terminal_outcome_is_idempotent(tmp_path: Path) -> None:
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.complete_chapter("ch08", "head-1", "report.md")
    run.finish("ready-to-merge")
    run.finish("different")
    assert run.snapshot()["outcome"] == "ready-to-merge"
    assert [event["kind"] for event in run.events].count("run-finished") == 1
    with pytest.raises(manifest.ManifestError, match="candidate head changed"):
        run.assert_resumable("head-2")


def test_artifact_hashes_are_stable_and_require_files(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact.md"
    artifact.write_text("content", encoding="utf-8")
    first = manifest.artifact_hashes(tmp_path, ["artifact.md"])
    assert first == manifest.artifact_hashes(tmp_path, ["artifact.md"])
    artifact.write_text("changed", encoding="utf-8")
    assert first != manifest.artifact_hashes(tmp_path, ["artifact.md"])
    with pytest.raises(manifest.ManifestError, match="missing"):
        manifest.artifact_hashes(tmp_path, ["absent.md"])


def test_torn_tail_is_repaired_once(tmp_path):
    run = manifest.RunManifest.open(tmp_path, IDENTITY)
    run.start_chapter("ch05", 3)
    with run.event_path.open("ab") as out:
        out.write(b'{"partial":"\xe2')
    recovered = manifest.RunManifest.load(tmp_path, repair_tail=True)
    assert recovered.events[-1]["kind"] == "torn-tail-dropped"
    assert recovered.snapshot()["attempts"] == {"ch05": 1}
    assert manifest.RunManifest.load(tmp_path).events == recovered.events
    with run.event_path.open("ab") as out:
        out.write(b"invalid\n")
    with pytest.raises(manifest.ManifestError):
        manifest.RunManifest.load(tmp_path, repair_tail=True)


def test_attempt_scoped_status_after_restart(tmp_path):
    import subprocess

    from runner_publication import PublicationRunner

    calls = []

    def execute(command, cwd):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    for retry_id, attempt, count in [("", 1, 1), ("", 1, 1), ("dispatch", 2, 2), ("dispatch", 2, 2), ("", 2, 2)]:
        run = manifest.RunManifest.open(tmp_path, IDENTITY)
        run.start_chapter("ch05", 2, retry_id=retry_id)
        runner = PublicationRunner(tmp_path, True, False, tmp_path, execute=execute)
        runner.manifest = run
        runner.status({"url": "https://example.org/7"}, "owner", 1, "Blocked", "Implementation")
        assert len(calls) == count
        assert run.snapshot()["attempts"] == {"ch05": attempt}
    assert len(run.snapshot()["completed_operations"]) == 2
