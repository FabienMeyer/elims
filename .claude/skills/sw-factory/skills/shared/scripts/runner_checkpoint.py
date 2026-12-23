"""Bind a delivery to the exact inputs used to recover its RunManifest."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import redact
from run_manifest import ManifestError, RunManifest, artifact_hashes


def open_checkpoint(
    root: Path, log_dir: Path, leaf: dict[str, Any], base: str, *, durable: bool = False
) -> RunManifest:
    identity = {
        "issue": leaf["issue"],
        "branch": leaf["branch"],
        "base": base,
        "policy_version": leaf["policy_version"],
        "workflow_profile": leaf["workflow_profile"],
        "risk": leaf["risk"],
        "artifacts": artifact_hashes(
            root,
            [leaf["plan"], leaf["prd"], leaf["specification"], leaf["architecture"]],
        ),
    }
    if login := os.environ.get("ELIMS_AUTOMATION_LOGIN"):
        identity["automation"] = {"mode": os.environ.get("ELIMS_AUTOMATION_MODE", "unknown"), "login": login}
    tip = restore(root, log_dir, leaf["issue"]) if durable else None
    manifest = RunManifest.open(log_dir, identity)
    manifest.remote_tip = tip
    return manifest


LIMIT = 4 * 1024 * 1024


def enabled() -> bool:
    return os.environ.get("ELIMS_DURABLE_RESUME") == "1"


def _git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=root, input=data, check=True, capture_output=True, timeout=90).stdout  # noqa: S603, S607


def _ref(issue: int) -> str:
    if type(issue) is not int or issue < 1:
        raise ManifestError("invalid checkpoint issue")
    return f"refs/elims/runs/{issue}"


def restore(root: Path, directory: Path, issue: int) -> str:
    ref = _ref(issue)
    listing = _git(root, "ls-remote", "--refs", "origin", ref).decode().strip()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "events.jsonl"
    if not listing:
        path.write_bytes(b"")
        return ""
    tip, _, name = listing.partition("\t")
    if name != ref or not re.fullmatch("[0-9a-f]{40}", tip):
        raise ManifestError("invalid checkpoint reference")
    _git(root, "fetch", "--no-tags", "origin", ref)
    blob = f"{tip}:events.jsonl"
    if not 0 < int(_git(root, "cat-file", "-s", blob)) <= LIMIT:
        raise ManifestError("invalid checkpoint size")
    path.write_bytes(_git(root, "cat-file", "blob", blob))
    RunManifest.load(directory, repair_tail=True)
    return tip


def save_checkpoint(root: Path, manifest: RunManifest) -> None:
    tip = manifest.remote_tip
    if tip is None:
        return
    ref = _ref(manifest.identity["issue"])
    lines = []
    for event in manifest.events:
        safe = redact.data(event)
        if safe["kind"] == "chapter-completed":
            safe["data"]["report"] = safe["data"]["chapter"] + "-report.md"
        lines.append(json.dumps(safe, sort_keys=True) + "\n")
    payload = "".join(lines).encode()
    if len(payload) > LIMIT:
        raise ManifestError("checkpoint too large")
    blob = _git(root, "hash-object", "-w", "--stdin", data=payload).strip()
    tree = _git(root, "mktree", data=b"100644 blob " + blob + b"\tevents.jsonl\n").decode().strip()
    parent = ["-p", tip] if tip else []
    commit = (
        _git(
            root,
            "-c",
            "user.name=eLIMS",
            "-c",
            "user.email=delivery@example.invalid",
            "commit-tree",
            tree,
            *parent,
            "-m",
            "Delivery checkpoint [skip ci]",
        )
        .decode()
        .strip()
    )
    _git(root, "push", f"--force-with-lease={ref}:{tip}", "origin", f"{commit}:{ref}")
    manifest.remote_tip = commit
