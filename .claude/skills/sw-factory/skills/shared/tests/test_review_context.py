"""Tests for the reviewer context packet."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "review_context.py"


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("review_context", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


context = load()


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603, S607


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    for name in ("prd.md", "spec.md", "adr.md"):
        (tmp_path / name).write_text(name, encoding="utf-8")
    (tmp_path / "app.py").write_text("A = 1\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    (tmp_path / "app.py").write_text("A = 2\nB = 3\n", encoding="utf-8")
    matrix = tmp_path / "docs" / "product" / "traceability"
    matrix.mkdir(parents=True)
    (matrix / "ISSUE-1.md").write_text("matrix", encoding="utf-8")
    return tmp_path


ARTIFACTS = {"prd": "prd.md", "specification": "spec.md", "architecture": "adr.md"}


def test_packet_has_paths_digests_anchor_and_no_content(repo: Path) -> None:
    packet = context.build(
        repo,
        base="main",
        head=None,
        leaf="ISSUE-1",
        artifacts=ARTIFACTS,
        matrix="docs/product/traceability/ISSUE-1.md",
        evidence=["artifacts/checks/unit.log"],
    )
    assert packet["approved"]["prd"]["path"] == "prd.md" and len(packet["approved"]["prd"]["sha256"]) == 64
    assert packet["anchor"]["source"] == "working-tree"
    assert [f["path"] for f in packet["changed_files"]] == ["app.py"]  # the matrix is excluded like in the anchor
    assert packet["changed_files"][0]["added"] == 2
    assert "A = 2" not in json.dumps(packet)


def test_packet_anchor_equals_the_review_anchor(repo: Path) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "change")
    packet = context.build(
        repo, base="main~1", head="HEAD", leaf="ISSUE-1", artifacts=ARTIFACTS, matrix=None, evidence=[]
    )
    anchor = subprocess.run(  # noqa: S603
        [sys.executable, str(SCRIPT.parent / "review_anchor.py"), "--base", "main~1", "--head", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    assert packet["anchor"] == json.loads(anchor.stdout)


def test_session_logs_and_missing_artifacts_are_refused(repo: Path) -> None:
    with pytest.raises(ValueError, match="session content"):
        context.build(
            repo,
            base="main",
            head=None,
            leaf="L",
            artifacts=ARTIFACTS,
            matrix=None,
            evidence=["artifacts/afk-delivery/7/ch05.jsonl"],
        )
    with pytest.raises(FileNotFoundError):
        context.build(repo, base="main", head=None, leaf="L", artifacts={"prd": "missing.md"}, matrix=None, evidence=[])


def test_changes_on_the_base_after_the_fork_are_not_listed(repo: Path) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "leaf work")
    git(repo, "branch", "leaf")
    git(repo, "checkout", "-q", "-b", "other", "main~1")
    (repo / "other.py").write_text("X = 1\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "another leaf")
    git(repo, "checkout", "-q", "leaf")
    packet = context.build(repo, base="other", head="leaf", leaf="L", artifacts=ARTIFACTS, matrix=None, evidence=[])
    assert [f["path"] for f in packet["changed_files"]] == ["app.py"]
