"""Offline flag compatibility and rollback instructions for AC-28 and AC-29."""

import sys
from pathlib import Path

import pytest

SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHARED / "scripts"))

import flow  # noqa: E402
import runner_checkpoint as checkpoints  # noqa: E402


@pytest.mark.parametrize("off", [None, "0"])
def test_gate_rollback_preserves_status_checks(tmp_path, monkeypatch, capsys, off):
    document = tmp_path / "docs/product/requirements/approved/PRD-099-example.md"
    document.parent.mkdir(parents=True)
    document.write_text("---\nid: PRD-099\nstatus: approved\napproved_by: Owner\n---\n")
    monkeypatch.setenv("ELIMS_AUTHENTICATED_GATES", "1")
    assert not flow.load(document).approved
    if off is None:
        monkeypatch.delenv("ELIMS_AUTHENTICATED_GATES")
    else:
        monkeypatch.setenv("ELIMS_AUTHENTICATED_GATES", off)
    assert flow.load(document).approved
    assert "lacks authenticated owner evidence" in capsys.readouterr().err
    document.write_text("---\nid: PRD-099\nstatus: draft\n---\n")
    assert not flow.load(document).approved


@pytest.mark.parametrize("off", [None, "0"])
def test_resume_rollback_uses_only_local_history(tmp_path, monkeypatch, off):
    leaf = dict(issue=7, branch="feat/7-test", policy_version="1", workflow_profile="critical", risk="high")
    for key in ("plan", "prd", "specification", "architecture"):
        leaf[key] = key
        (tmp_path / key).write_text(key)
    logs = tmp_path / "logs"

    def open_run():
        return checkpoints.open_checkpoint(tmp_path, logs, leaf, "base", durable=checkpoints.enabled())

    def offline(*args, **kwargs):
        raise ConnectionError("remote unavailable")

    monkeypatch.setattr(checkpoints, "_git", offline)
    monkeypatch.setenv("ELIMS_DURABLE_RESUME", "1")
    with pytest.raises(ConnectionError):
        open_run()
    if off is None:
        monkeypatch.delenv("ELIMS_DURABLE_RESUME")
    else:
        monkeypatch.setenv("ELIMS_DURABLE_RESUME", off)
    run = open_run()
    run.start_chapter("ch05", 3)
    run.complete_chapter("ch05", "head", "report.md")
    checkpoints.save_checkpoint(tmp_path, run)
    resumed = open_run()
    assert resumed.remote_tip is None
    assert resumed.snapshot()["completed_chapters"] == ["ch05"]
    resumed.assert_resumable("head")
    with pytest.raises(checkpoints.ManifestError, match="candidate head changed"):
        resumed.assert_resumable("other")


def test_drill_documents_retirement_boundary():
    guide = (SHARED.parents[4] / "docs/operations/afk-implementation.md").read_text(encoding="utf-8")
    assert "A revert does not undo PAT retirement." in guide
    assert "ELIMS_AUTHENTICATED_GATES=0" in guide and "ELIMS_DURABLE_RESUME=0" in guide
